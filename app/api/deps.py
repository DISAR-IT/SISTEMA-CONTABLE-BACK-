from typing import Generator, Optional
from fastapi import Depends, HTTPException, status, Request
from starlette.requests import HTTPConnection
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import CredentialsException, PermissionDeniedException
from app.models.user import User, UserRole
from app.models.seller import Seller
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.services.rbac_service import RBACService
from app.models.rbac import UserRoleLink
from sqlalchemy import select

# Esquema de autenticación
security = HTTPBearer()


# Dependencia mejorada que configura user_id en session.info para auditoría
async def get_db_with_audit(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> AsyncSession:
    """Obtener sesión de base de datos con contexto configurado para auditoría.
    
    Configura session.info con user_id, company_id y emission_point_id si están disponibles.
    """
    if hasattr(db, 'info') and db.info is not None:
        # Intentar obtener valores desde request.state
        user_id = getattr(request.state, "user_id", None)
        company_id = getattr(request.state, "company_id", None)
        emission_point_id = getattr(request.state, "emission_point_id", None)
        
        if user_id is not None:
            db.info["user_id"] = user_id
        if company_id is not None:
            db.info["company_id"] = company_id
        if emission_point_id is not None:
            db.info["point_emission_id"] = emission_point_id
    
    return db


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Obtener usuario actual desde token JWT y configurar user_id para auditoría."""
    auth_service = AuthService(db)
    try:
        user = await auth_service.get_current_user(credentials.credentials)
        # Configurar user_id en request.state para auditoría
        request.state.user_id = user.id
        # También configurarlos directamente en session.info para auditoría
        if hasattr(db, 'info') and db.info is not None:
            db.info["user_id"] = user.id
            # El middleware ya debería haber configurado company_id y emission_point_id en request.state
            company_id = getattr(request.state, "company_id", None)
            emission_point_id = getattr(request.state, "emission_point_id", None)
            if company_id:
                db.info["company_id"] = company_id
            if emission_point_id:
                db.info["point_emission_id"] = emission_point_id
        return user
    except Exception as e:
        raise CredentialsException(str(e))


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Obtener usuario actual activo"""
    if not current_user.is_active:
        raise CredentialsException("Usuario inactivo")
    return current_user


def require_role(required_role: UserRole):
    """Requiere un rol clásico o, si el usuario tiene roles personalizados, el permiso de la ruta actual."""
    async def role_checker(
        request: Request,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        # Rol clásico
        if current_user.role == UserRole.ADMIN or current_user.role == required_role:
            return current_user
        # ¿Tiene roles personalizados?
        res = await db.execute(select(UserRoleLink).where(UserRoleLink.user_id == current_user.id))
        has_custom = res.first() is not None
        if not has_custom:
            raise PermissionDeniedException(f"Se requiere rol {required_role.value}")
        # Verificación por permiso de ruta
        route = request.scope.get("route")
        if not route:
            raise PermissionDeniedException(f"Se requiere rol {required_role.value}")
        route_path = getattr(route, "path", None)
        method = request.method.upper()
        tag = None
        try:
            tag_list = getattr(route, "tags", []) or []
            tag = tag_list[0] if tag_list else None
        except Exception:
            tag = None
        code = ":".join(filter(None, [tag or "api", method, route_path]))
        rbac = RBACService(db)
        if await rbac.user_has_permission(user_id=current_user.id, permission_code=code):
            return current_user
        raise PermissionDeniedException(f"Se requiere rol {required_role.value}")
    return role_checker


def require_roles(required_roles: list[UserRole]):
    """Permite si el usuario tiene uno de los roles clásicos o un permiso equivalente (vía roles personalizados)."""
    async def role_checker(
        request: Request,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        # Roles clásicos
        if current_user.role == UserRole.ADMIN or current_user.role in required_roles:
            return current_user
        # ¿Tiene roles personalizados?
        res = await db.execute(select(UserRoleLink).where(UserRoleLink.user_id == current_user.id))
        has_custom = res.first() is not None
        roles_str = ", ".join([role.value for role in required_roles])
        if not has_custom:
            raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
        # Verificación por permiso de ruta
        route = request.scope.get("route")
        if not route:
            raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
        route_path = getattr(route, "path", None)
        method = request.method.upper()
        tag = None
        try:
            tag_list = getattr(route, "tags", []) or []
            tag = tag_list[0] if tag_list else None
        except Exception:
            tag = None
        code = ":".join(filter(None, [tag or "api", method, route_path]))
        rbac = RBACService(db)
        if await rbac.user_has_permission(user_id=current_user.id, permission_code=code):
            return current_user
        raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
    return role_checker


# Dependencias específicas por rol
require_admin = require_role(UserRole.ADMIN)
require_vendedor = require_role(UserRole.VENDEDOR)
require_contador = require_role(UserRole.CONTADOR)
require_admin_or_vendedor = require_roles([UserRole.ADMIN, UserRole.VENDEDOR])
require_admin_or_contador = require_roles([UserRole.ADMIN, UserRole.CONTADOR])


# Dependencias para servicios
async def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


async def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(db)


async def get_company_context(request: Request) -> int:
    """Obtener company_id desde el middleware (headers)."""
    company_id = getattr(request.state, "company_id", None)
    if company_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Company context not provided")
    return int(company_id)


async def get_establishment_context(request: Request) -> int:
    """Obtener establishment_id (punto de emisión) desde el middleware (headers)."""
    establishment_id = getattr(request.state, "emission_point_id", None)
    if establishment_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Establishment context not provided")
    return int(establishment_id)


async def get_optional_establishment_context(request: Request) -> Optional[int]:
    """Obtener establishment_id (punto de emisión) desde el middleware (headers) de forma opcional."""
    establishment_id = getattr(request.state, "emission_point_id", None)
    if establishment_id is None:
        return None
    return int(establishment_id)


async def get_rbac_service(db: AsyncSession = Depends(get_db)) -> RBACService:
    return RBACService(db)


async def get_current_seller(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> Seller:
    """Obtener vendedor actual desde token JWT"""
    auth_service = AuthService(db)
    try:
        seller = await auth_service.get_current_seller(credentials.credentials)
        # Configurar seller_id en request.state para auditoría si es necesario
        request.state.seller_id = seller.id
        request.state.company_id = seller.company_id
        return seller
    except Exception as e:
        raise CredentialsException(str(e))


async def get_current_active_seller(
    current_seller: Seller = Depends(get_current_seller)
) -> Seller:
    """Obtener vendedor actual activo"""
    if not current_seller.is_active:
        raise CredentialsException("Vendedor inactivo")
    return current_seller


async def permission_guard(
    request: HTTPConnection,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Guarda de permisos opcional y no intrusiva.
    - No bloquea rutas públicas ni de autenticación.
    - Si no hay Authorization, no hace nada.
    - Si hay Authorization: obtiene usuario y aplica verificación solo si el usuario tiene roles personalizados.
    """
    # No aplicar guardia en rutas de autenticación ni públicas
    path = request.url.path
    if path.startswith("/api/v1/auth") or path in ("/", "/health") or path.endswith("/users/me/password"):
        return

    # Si no hay token, no aplicamos guardia (las rutas protegidas ya exigirán auth por sus dependencias)
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return

    # Intentar obtener usuario desde token
    token = auth_header.replace("Bearer ", "").strip()
    auth_service = AuthService(db)
    try:
        current_user = await auth_service.get_current_user(token)
    except Exception:
        # Si el token es inválido, dejamos que las dependencias específicas de cada endpoint fallen
        return

    # Admin siempre permitido
    if current_user.role == UserRole.ADMIN:
        return

    # Verificar si el usuario tiene roles personalizados asignados
    res = await db.execute(select(UserRoleLink).where(UserRoleLink.user_id == current_user.id))
    has_custom_roles = res.first() is not None
    if not has_custom_roles:
        # Mantener compatibilidad con roles existentes si no hay roles personalizados
        return

    # Construir código de permiso basado en ruta
    route = request.scope.get("route")
    if not route:
        return
    methods = getattr(route, "methods", []) or []
    route_path = getattr(route, "path", None)
    if not methods or not route_path:
        return
    method = request.scope.get("method", "GET").upper()
    tag = None
    try:
        tag_list = getattr(route, "tags", []) or []
        tag = tag_list[0] if tag_list else None
    except Exception:
        tag = None
    code = ":".join(filter(None, [tag or "api", method, route_path]))
    rbac = RBACService(db)
    ok = await rbac.user_has_permission(user_id=current_user.id, permission_code=code)
    if not ok:
        raise PermissionDeniedException("Permiso insuficiente para acceder a este recurso")


def require_roles_or_permission(required_roles: list[UserRole]):
    """Permite acceso si:
    - el usuario tiene uno de los roles requeridos (o es ADMIN), o
    - el usuario tiene roles personalizados y cuenta con el permiso de la ruta actual.
    """
    async def checker(
        request: Request,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        # Rol clásico
        if current_user.role == UserRole.ADMIN or current_user.role in required_roles:
            return current_user
        # ¿Tiene roles personalizados?
        res = await db.execute(select(UserRoleLink).where(UserRoleLink.user_id == current_user.id))
        has_custom = res.first() is not None
        if not has_custom:
            roles_str = ", ".join([role.value for role in required_roles])
            raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
        # Construir permiso por ruta
        route = request.scope.get("route")
        if not route:
            raise PermissionDeniedException("Permiso insuficiente para acceder a este recurso")
        route_path = getattr(route, "path", None)
        method = request.method.upper()
        tag = None
        try:
            tag_list = getattr(route, "tags", []) or []
            tag = tag_list[0] if tag_list else None
        except Exception:
            tag = None
        code = ":".join(filter(None, [tag or "api", method, route_path]))
        rbac = RBACService(db)
        if await rbac.user_has_permission(user_id=current_user.id, permission_code=code):
            return current_user
        roles_str = ", ".join([role.value for role in required_roles])
        raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
    return checker
