from typing import Generator, Optional
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import CredentialsException, PermissionDeniedException
from app.models.user import User, UserRole
from app.services.auth_service import AuthService
from app.services.user_service import UserService

# Esquema de autenticación
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Obtener usuario actual desde token JWT"""
    auth_service = AuthService(db)
    try:
        user = await auth_service.get_current_user(credentials.credentials)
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
    """Decorador para requerir un rol específico"""
    def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role != required_role and current_user.role != UserRole.ADMIN:
            raise PermissionDeniedException(f"Se requiere rol {required_role.value}")
        return current_user
    return role_checker


def require_roles(required_roles: list[UserRole]):
    """Decorador para requerir uno de varios roles"""
    def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role not in required_roles and current_user.role != UserRole.ADMIN:
            roles_str = ", ".join([role.value for role in required_roles])
            raise PermissionDeniedException(f"Se requiere uno de los roles: {roles_str}")
        return current_user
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
