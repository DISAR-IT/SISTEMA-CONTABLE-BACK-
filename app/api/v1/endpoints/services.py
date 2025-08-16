from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db
from app.core.database import get_db
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceResponse, ServiceSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=ListResponse[ServiceResponse])
async def get_services(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Obtener lista de servicios"""
    # TODO: Implementar servicio de servicios
    return ListResponse(
        data=[],
        total=0,
        page=page,
        size=size,
        pages=0,
        message="Lista de servicios obtenida"
    )


@router.get("/{service_id}", response_model=DataResponse[ServiceResponse])
async def get_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Obtener servicio por ID"""
    # TODO: Implementar servicio de servicios
    return DataResponse(
        data=None,
        message="Servicio obtenido"
    )


@router.post("/", response_model=DataResponse[ServiceResponse])
async def create_service(
    service_data: ServiceCreate,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Crear nuevo servicio"""
    # TODO: Implementar servicio de servicios
    return DataResponse(
        data=None,
        message="Servicio creado exitosamente"
    )


@router.put("/{service_id}", response_model=DataResponse[ServiceResponse])
async def update_service(
    service_id: int,
    service_data: ServiceUpdate,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Actualizar servicio"""
    # TODO: Implementar servicio de servicios
    return DataResponse(
        data=None,
        message="Servicio actualizado exitosamente"
    )


@router.delete("/{service_id}")
async def delete_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Eliminar servicio"""
    # TODO: Implementar servicio de servicios
    return DataResponse(
        data=None,
        message="Servicio eliminado exitosamente"
    )
