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
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserToken, TokenData
from app.services.user_service import UserService


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_service = UserService(db)
    
    async def authenticate_user(self, email: str, password: str, company_id: Optional[int] = None) -> Optional[User]:
        """Autenticar usuario con email y contraseña"""
        user = await self.user_service.get_user_by_email(email, company_id)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
    
    async def login(self, user_credentials: UserLogin) -> UserToken:
        """Iniciar sesión y generar tokens"""
        user = await self.authenticate_user(user_credentials.email, user_credentials.password)
        if not user:
            raise CredentialsException("Email o contraseña incorrectos")
        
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
        
        return UserToken(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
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
