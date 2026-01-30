from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_auth_service
from app.core.database import get_db
from app.schemas.user import UserLogin, UserToken, UserCreate, UserResponse, LoginExtendedResponse
from app.schemas.seller import SellerLogin, SellerLoginResponse
from app.schemas.common import DataResponse
from app.services.auth_service import AuthService
from app.services.rbac_service import RBACService
from app.models.user import User
from app.schemas.user import UserPermissionsResponse
from app.api.deps import get_current_active_user

router = APIRouter()


@router.post("/login", response_model=DataResponse[LoginExtendedResponse])
async def login(
    user_credentials: UserLogin,
    auth_service: AuthService = Depends(get_auth_service)
):
    """Iniciar sesión"""
    try:
        token_data = await auth_service.login(user_credentials)
        return DataResponse(
            data=token_data,
            message="Inicio de sesión exitoso"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


@router.post("/refresh", response_model=DataResponse[UserToken])
async def refresh_token(
    refresh_token: str,
    auth_service: AuthService = Depends(get_auth_service)
):
    """Renovar token de acceso"""
    try:
        token_data = await auth_service.refresh_token(refresh_token)
        return DataResponse(
            data=token_data,
            message="Token renovado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


@router.post("/register", response_model=DataResponse[UserResponse])
async def register(
    user_data: UserCreate,
    auth_service: AuthService = Depends(get_auth_service)
):
    """Registrar nuevo usuario"""
    try:
        user = await auth_service.register_user(user_data)
        return DataResponse(
            data=UserResponse.model_validate(user),
            message="Usuario registrado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/seller/login", response_model=DataResponse[SellerLoginResponse])
async def seller_login(
    seller_credentials: SellerLogin,
    auth_service: AuthService = Depends(get_auth_service)
):
    """Iniciar sesión como vendedor usando email e identificación"""
    try:
        token_data = await auth_service.seller_login(seller_credentials)
        return DataResponse(
            data=token_data,
            message="Inicio de sesión exitoso"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )

@router.get("/me/permissions", response_model=DataResponse[UserPermissionsResponse])
async def get_my_permissions(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Obtener permisos y roles del usuario actual"""
    try:
        rbac_service = RBACService(db)
        
        # Obtener roles y códigos de permiso
        rbac_roles = await rbac_service.list_roles_by_user(user_id=current_user.id)
        permission_codes = await rbac_service.get_user_permission_codes(user_id=current_user.id)
        
        # Convertir a schemas
        from app.schemas.rbac import RoleLite
        roles_lite = [RoleLite.model_validate(role) for role in rbac_roles]
        
        return DataResponse(
            data=UserPermissionsResponse(
                role=current_user.role,
                rbac_roles=roles_lite,
                rbac_permission_codes=permission_codes
            ),
            message="Permisos obtenidos exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
