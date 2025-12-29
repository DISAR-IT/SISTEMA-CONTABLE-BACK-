from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, get_company_context, require_roles_or_permission, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.schemas.client import ClientCreate, ClientUpdate, ClientResponse, ClientSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.client_service import ClientService

router = APIRouter()


@router.get("/", response_model=ListResponse[ClientResponse])
async def get_clients(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de clientes de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ClientSearch(search=search) if search else None
    
    client_service = ClientService(db)
    clients, total = await client_service.get_clients(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[ClientResponse.model_validate(client) for client in clients],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de clientes obtenida"
    )


@router.get("/{client_id}", response_model=DataResponse[ClientResponse])
async def get_client(
    client_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener cliente por ID de la empresa del usuario"""
    client_service = ClientService(db)
    client = await client_service.get_client_by_id(client_id, company_id)
    
    if not client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado"
        )
    
    return DataResponse(
        data=ClientResponse.model_validate(client),
        message="Cliente obtenido"
    )


@router.post("/", response_model=DataResponse[ClientResponse])
async def create_client(
    client_data: ClientCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo cliente en la empresa del usuario"""
    client_service = ClientService(db)
    client = await client_service.create_client(client_data, company_id, point_emission_id=emission_point_id)
    
    return DataResponse(
        data=ClientResponse.model_validate(client),
        message="Cliente creado exitosamente"
    )


@router.put("/{client_id}", response_model=DataResponse[ClientResponse])
async def update_client(
    client_id: int,
    client_data: ClientUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar cliente de la empresa del usuario"""
    client_service = ClientService(db)
    client = await client_service.update_client(client_id, client_data, company_id)
    
    return DataResponse(
        data=ClientResponse.model_validate(client),
        message="Cliente actualizado exitosamente"
    )


@router.delete("/{client_id}")
async def delete_client(
    client_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar cliente permanentemente de la empresa del usuario"""
    client_service = ClientService(db)
    await client_service.delete_client(client_id, company_id)
    
    return DataResponse(
        data=None,
        message="Cliente eliminado exitosamente"
    )


@router.patch("/{client_id}/deactivate", response_model=DataResponse[ClientResponse])
async def deactivate_client(
    client_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar cliente de la empresa del usuario"""
    client_service = ClientService(db)
    client = await client_service.deactivate_client(client_id, company_id)
    
    return DataResponse(
        data=ClientResponse.model_validate(client),
        message="Cliente desactivado exitosamente"
    )


@router.patch("/{client_id}/activate", response_model=DataResponse[ClientResponse])
async def activate_client(
    client_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar cliente de la empresa del usuario"""
    client_service = ClientService(db)
    client = await client_service.activate_client(client_id, company_id)
    
    return DataResponse(
        data=ClientResponse.model_validate(client),
        message="Cliente activado exitosamente"
    )
