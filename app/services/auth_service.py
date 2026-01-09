from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import Depends

from app.core.security import (
    verify_password, 
    get_password_hash, 
    create_access_token, 
    create_refresh_token,
    verify_token
)
from app.core.config import settings
from app.core.exceptions import CredentialsException, NotFoundException
from app.models.user import User, UserCompany
from app.models.company import Company
from app.models.establishment import Establishment
from app.models.seller import Seller
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserToken,
    TokenData,
    LoginExtendedResponse,
    UserSummary,
    CompanyLite,
    EmissionPointLite,
)
from app.services.user_service import UserService
from app.services.rbac_service import RBACService
from app.services.seller_service import SellerService
from app.schemas.seller import SellerLogin, SellerLoginResponse, SellerSummary, SellerToken


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_service = UserService(db)
        self.seller_service = SellerService(db)
    
    async def authenticate_user(self, email: Optional[str] = None, username: Optional[str] = None, password: str = "", company_id: Optional[int] = None) -> Optional[User]:
        """Autenticar usuario con email o nombre de usuario y contraseña"""
        user = None
        
        # Intentar buscar por email primero si está presente
        if email:
            user = await self.user_service.get_user_by_email(email, company_id)
        
        # Si no se encontró por email, intentar por username
        if not user and username:
            user = await self.user_service.get_user_by_username(username, company_id)
        
        if not user:
            return None
        
        if not verify_password(password, user.hashed_password):
            return None
        
        return user
    
    async def login(self, user_credentials: UserLogin) -> LoginExtendedResponse:
        """Iniciar sesión y generar tokens"""
        user = await self.authenticate_user(
            email=user_credentials.email,
            username=user_credentials.username,
            password=user_credentials.password
        )
        if not user:
            raise CredentialsException("Email/nombre de usuario o contraseña incorrectos")
        
        if not user.is_active:
            raise CredentialsException("Usuario inactivo")
        
        # Actualizar último login
        user.last_login = datetime.utcnow()
        await self.db.commit()
        
        # Generar tokens
        access_token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value, "company_id": user.company_id}
        )
        refresh_token = create_refresh_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value, "company_id": user.company_id}
        )
        
        # Listar compañías del usuario (incluyendo la primaria user.company_id)
        companies = []
        # primaria
        res = await self.db.execute(select(Company).where(Company.id == user.company_id))
        primary_company = res.scalar_one_or_none()
        if primary_company:
            comp_est = await self.db.execute(select(Establishment).where(Establishment.company_id == primary_company.id))
            ests = comp_est.scalars().all()
            companies.append({
                "id": primary_company.id,
                "name": primary_company.name,
                "emission_points": [
                    {"id": e.id, "code": e.code, "name": e.info or e.address} for e in ests
                ]
            })

        # adicionales por relación
        res = await self.db.execute(select(UserCompany).where(UserCompany.user_id == user.id))
        links = res.scalars().all()
        for link in links:
            if primary_company and link.company_id == primary_company.id:
                continue
            c_res = await self.db.execute(select(Company).where(Company.id == link.company_id))
            comp = c_res.scalar_one_or_none()
            if not comp:
                continue
            comp_est = await self.db.execute(select(Establishment).where(Establishment.company_id == comp.id))
            ests = comp_est.scalars().all()
            companies.append({
                "id": comp.id,
                "name": comp.name,
                "emission_points": [
                    {"id": e.id, "code": e.code, "name": e.info or e.address} for e in ests
                ]
            })

        # Construir respuesta extendida tipada
        rbac = RBACService(self.db)
        user_roles = await rbac.list_roles_by_user(user_id=user.id)
        perm_codes = await rbac.get_user_permission_codes(user_id=user.id)
        user_summary = UserSummary(
            id=user.id,
            email=user.email,
            username=user.username,
            full_name=user.full_name,
            role=user.role,
            company_id=user.company_id,
            is_active=user.is_active,
            is_verified=user.is_verified,
            last_login=user.last_login,
            rbac_roles=[
                # RoleLite.from_orm(...) no está importado directamente; UserSummary aceptará dicts por BaseModel
                # Usamos los atributos necesarios para RoleLite
                {
                    "id": r.id,
                    "code": r.code,
                    "name": r.name,
                    "company_id": r.company_id,
                    "is_system": r.is_system,
                }
                for r in user_roles
            ],
            rbac_permission_codes=perm_codes,
        )

        companies_typed: list[CompanyLite] = []
        for c in companies:
            eps = [EmissionPointLite(**ep) for ep in c.get("emission_points", [])]
            companies_typed.append(CompanyLite(id=c["id"], name=c["name"], emission_points=eps))

        return LoginExtendedResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_summary,
            companies=companies_typed,
        )
    
    async def refresh_token(self, refresh_token: str) -> UserToken:
        """Renovar token de acceso usando refresh token"""
        payload = verify_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise CredentialsException("Token de refresh inválido")
        
        user_id = payload.get("sub")
        if not user_id:
            raise CredentialsException("Token inválido")
        
        user = await self.user_service.get_user_by_id(int(user_id))
        if not user or not user.is_active:
            raise CredentialsException("Usuario no encontrado o inactivo")
        
        # Generar nuevos tokens
        access_token = create_access_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value, "company_id": user.company_id}
        )
        new_refresh_token = create_refresh_token(
            data={"sub": str(user.id), "email": user.email, "role": user.role.value, "company_id": user.company_id}
        )
        
        return UserToken(
            access_token=access_token,
            refresh_token=new_refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    
    async def get_current_user(self, token: str) -> User:
        """Obtener usuario actual desde token"""
        payload = verify_token(token)
        if not payload or payload.get("type") != "access":
            raise CredentialsException("Token de acceso inválido")
        
        user_id = payload.get("sub")
        if not user_id:
            raise CredentialsException("Token inválido")
        
        user = await self.user_service.get_user_by_id(int(user_id))
        if not user:
            raise NotFoundException("Usuario no encontrado")
        
        if not user.is_active:
            raise CredentialsException("Usuario inactivo")
        
        return user
    
    async def register_user(self, user_data: UserCreate) -> User:
        """Registrar nuevo usuario"""
        # Verificar si el email ya existe
        existing_user = await self.user_service.get_user_by_email(user_data.email)
        if existing_user:
            raise CredentialsException("El email ya está registrado")
        
        # Verificar si el username ya existe
        existing_username = await self.user_service.get_user_by_username(user_data.username)
        if existing_username:
            raise CredentialsException("El nombre de usuario ya está en uso")
        
        # Crear usuario
        hashed_password = get_password_hash(user_data.password)
        user = User(
            company_id=user_data.company_id,
            email=user_data.email,
            username=user_data.username,
            full_name=user_data.full_name,
            hashed_password=hashed_password,
            role=user_data.role
        )
        
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        
        return user
    
    async def authenticate_seller(self, email: str, password: str, company_id: Optional[int] = None) -> Optional[Seller]:
        """Autenticar vendedor con email y contraseña (identificación)"""
        # Buscar vendedor por email
        seller = await self.seller_service.get_seller_by_email(email, company_id)
        
        if not seller:
            return None
        
        # Verificar que esté activo
        if not seller.is_active:
            return None
        
        # Verificar que la contraseña sea la identificación
        if password != seller.identification:
            return None
        
        return seller
    
    async def seller_login(self, seller_credentials: SellerLogin, company_id: Optional[int] = None) -> SellerLoginResponse:
        """Iniciar sesión de vendedor y generar tokens"""
        seller = await self.authenticate_seller(
            email=seller_credentials.email,
            password=seller_credentials.password,
            company_id=company_id
        )
        
        if not seller:
            raise CredentialsException("Email o contraseña incorrectos")
        
        if not seller.is_active:
            raise CredentialsException("Vendedor inactivo")
        
        # Generar tokens con información del vendedor
        access_token = create_access_token(
            data={
                "sub": f"seller_{seller.id}",
                "email": seller_credentials.email,
                "role": "SELLER",
                "company_id": seller.company_id,
                "seller_id": seller.id
            }
        )
        refresh_token = create_refresh_token(
            data={
                "sub": f"seller_{seller.id}",
                "email": seller_credentials.email,
                "role": "SELLER",
                "company_id": seller.company_id,
                "seller_id": seller.id
            }
        )
        
        # Construir respuesta
        seller_summary = SellerSummary(
            id=seller.id,
            identification=seller.identification,
            full_name=seller.full_name,
            business_name=seller.business_name,
            company_id=seller.company_id,
            is_active=seller.is_active,
            emails=seller.emails if seller.emails else []
        )
        
        return SellerLoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            seller=seller_summary
        )
    
    async def get_current_seller(self, token: str) -> Seller:
        """Obtener vendedor actual desde token"""
        payload = verify_token(token)
        if not payload or payload.get("type") != "access":
            raise CredentialsException("Token de acceso inválido")
        
        seller_id_str = payload.get("sub")
        if not seller_id_str or not seller_id_str.startswith("seller_"):
            raise CredentialsException("Token inválido para vendedor")
        
        try:
            seller_id = int(seller_id_str.replace("seller_", ""))
        except ValueError:
            raise CredentialsException("Token inválido")
        
        seller = await self.seller_service.get_seller_by_id(seller_id, payload.get("company_id"))
        if not seller:
            raise NotFoundException("Vendedor no encontrado")
        
        if not seller.is_active:
            raise CredentialsException("Vendedor inactivo")
        
        return seller
