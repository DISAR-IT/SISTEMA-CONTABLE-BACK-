from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_active_user, 
    get_current_user,
    require_admin, 
    require_admin_or_contador,
    get_user_service,
    get_company_context
)
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserPasswordUpdate
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.services.user_service import UserService

router = APIRouter()


@router.get("/me", response_model=DataResponse[UserResponse])
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Obtener información del usuario actual"""
    return DataResponse(
        data=UserResponse.from_orm(current_user),
        message="Información del usuario obtenida"
    )


@router.put("/me/password")
async def update_current_user_password(
    password_data: UserPasswordUpdate,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """Actualizar contraseña del usuario actual
    
    Permite el cambio de contraseña si:
    - El usuario está activo.
    - El usuario NO está verificado (incluso si está inactive, para permitir activación).
    
    Bloquea si:
    - El usuario está inactivo Y verificado (ej: usuario baneado).
    """
    # Verificar permisos manualmente
    if not current_user.is_active and current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuario inactivo"
        )

    try:
        await user_service.update_password(current_user.id, password_data)
        return DataResponse(
            data=None,
            message="Contraseña actualizada exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/", response_model=ListResponse[UserResponse])
async def get_users(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    role: Optional[UserRole] = Query(None, description="Filtrar por rol"),
    is_active: Optional[bool] = Query(None, description="Filtrar por estado activo"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Obtener lista de usuarios de la empresa del usuario actual"""
    pagination = PaginationParams(page=page, size=size, search=search)
    
    try:
        users, total = await user_service.get_users(
            pagination=pagination,
            company_id=company_id,
            role=role,
            is_active=is_active
        )
        
        pages = (total + size - 1) // size
        
        return ListResponse(
            data=[UserResponse.from_orm(user) for user in users],
            total=total,
            page=page,
            size=size,
            pages=pages,
            message="Lista de usuarios obtenida"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{user_id}", response_model=DataResponse[UserResponse])
async def get_user(
    user_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Obtener usuario por ID dentro de la empresa del usuario actual"""
    try:
        user = await user_service.get_user_by_id(user_id, company_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado"
            )
        
        return DataResponse(
            data=UserResponse.from_orm(user),
            message="Usuario obtenido"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/", response_model=DataResponse[UserResponse])
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Crear nuevo usuario en la empresa del usuario actual"""
    try:
        user = await user_service.create_user(user_data, company_id)
        return DataResponse(
            data=UserResponse.from_orm(user),
            message="Usuario creado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/{user_id}", response_model=DataResponse[UserResponse])
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Actualizar usuario de la empresa del usuario actual"""
    try:
        user = await user_service.update_user(user_id, user_data, company_id)
        return DataResponse(
            data=UserResponse.from_orm(user),
            message="Usuario actualizado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Eliminar usuario permanentemente dentro de la empresa del usuario actual"""
    try:
        await user_service.delete_user(user_id, company_id)
        return DataResponse(
            data=None,
            message="Usuario eliminado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.patch("/{user_id}/deactivate", response_model=DataResponse[UserResponse])
async def deactivate_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Desactivar usuario (is_active=False) dentro de la empresa del usuario actual"""
    try:
        user = await user_service.deactivate_user(user_id, company_id)
        return DataResponse(
            data=UserResponse.from_orm(user),
            message="Usuario desactivado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/{user_id}/activate", response_model=DataResponse[UserResponse])
async def activate_user(
    user_id: int,
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    user_service: UserService = Depends(get_user_service)
):
    """Activar usuario dentro de la empresa del usuario actual"""
    try:
        user = await user_service.activate_user(user_id, company_id)
        return DataResponse(
            data=UserResponse.from_orm(user),
            message="Usuario activado exitosamente"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
