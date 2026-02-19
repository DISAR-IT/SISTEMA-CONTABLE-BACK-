from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_active_user,
    get_db,
    get_company_context,
    require_admin_or_vendedor,
)
from app.models.user import User
from app.schemas.retention import (
    RetentionTypeCreate,
    RetentionTypeUpdate,
    RetentionTypeResponse,
    RetentionCreate,
    RetentionResponse,
    RetentionSearch,
    RetentionStatusUpdate,
    RetentionUpdate,
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.services.retention_service import RetentionService

router = APIRouter()

# --- Retention Types ---


@router.get("/types", response_model=ListResponse[RetentionTypeResponse])
async def get_retention_types(
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Obtener todos los tipos de retención de la empresa."""
    service = RetentionService(db)
    types = await service.get_retention_types(company_id)
    return ListResponse(
        data=[RetentionTypeResponse.from_orm_obj(t) for t in types],
        total=len(types),
        page=1,
        size=len(types),
        pages=1,
        message="Tipos de retención obtenidos",
    )


@router.post("/types", response_model=DataResponse[RetentionTypeResponse])
async def create_retention_type(
    data: RetentionTypeCreate,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Crear un nuevo tipo de retención."""
    service = RetentionService(db)
    rt = await service.create_retention_type(data, company_id)
    return DataResponse(
        data=RetentionTypeResponse.from_orm_obj(rt), message="Tipo de retención creado"
    )


@router.put("/types/{rt_id}", response_model=DataResponse[RetentionTypeResponse])
async def update_retention_type(
    rt_id: int,
    data: RetentionTypeUpdate,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Actualizar un tipo de retención."""
    service = RetentionService(db)
    rt = await service.update_retention_type(rt_id, data, company_id)
    return DataResponse(
        data=RetentionTypeResponse.from_orm_obj(rt),
        message="Tipo de retención actualizado",
    )


@router.delete("/types/{rt_id}")
async def delete_retention_type(
    rt_id: int,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Eliminar un tipo de retención."""
    service = RetentionService(db)
    await service.delete_retention_type(rt_id, company_id)
    return DataResponse(data=None, message="Tipo de retención eliminado")


# --- Retentions ---


@router.get("/", response_model=ListResponse[RetentionResponse])
async def get_retentions(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    supplier_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Listar retenciones con paginación y filtros."""
    pagination = PaginationParams(page=page, size=size)
    search_params = RetentionSearch(
        search=search, supplier_id=supplier_id, status=status
    )

    service = RetentionService(db)
    retentions, total = await service.get_retentions(
        company_id, pagination, search_params
    )

    pages = (total + size - 1) // size
    return ListResponse(
        data=[RetentionResponse.model_validate(r) for r in retentions],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de retenciones obtenida",
    )


@router.get("/{retention_id}", response_model=DataResponse[RetentionResponse])
async def get_retention(
    retention_id: int,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Obtener una retención por ID."""
    service = RetentionService(db)
    retention = await service.get_retention_by_id(retention_id, company_id)
    if not retention:
        raise HTTPException(status_code=404, detail="Retención no encontrada")
    return DataResponse(
        data=RetentionResponse.model_validate(retention), message="Retención obtenida"
    )


@router.get("/purchase/{purchase_id}", response_model=ListResponse[RetentionResponse])
async def get_retentions_by_purchase(
    purchase_id: int,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Obtener todas las retenciones asociadas a una compra específica."""
    service = RetentionService(db)
    retentions = await service.get_retentions_by_purchase(purchase_id, company_id)
    return ListResponse(
        data=[RetentionResponse.model_validate(r) for r in retentions],
        total=len(retentions),
        page=1,
        size=len(retentions),
        pages=1,
        message=f"Retenciones de la compra {purchase_id} obtenidas",
    )


@router.post("/", response_model=DataResponse[RetentionResponse])
async def create_retention(
    data: RetentionCreate,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Crear una nueva retención (en estado BORRADOR)."""
    service = RetentionService(db)
    retention = await service.create_retention(data, company_id, current_user.id)
    return DataResponse(
        data=RetentionResponse.model_validate(retention),
        message="Retención creada exitosamente",
    )


@router.put("/{retention_id}", response_model=DataResponse[RetentionResponse])
async def update_retention(
    retention_id: int,
    data: RetentionUpdate,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Actualizar una retención existente."""
    service = RetentionService(db)
    retention = await service.update_retention(retention_id, data, company_id)
    return DataResponse(
        data=RetentionResponse.model_validate(retention),
        message="Retención actualizada exitosamente",
    )


@router.patch("/{retention_id}/status", response_model=DataResponse[RetentionResponse])
async def update_retention_status(
    retention_id: int,
    status_data: RetentionStatusUpdate,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Actualizar el estado de una retención (e.g., de DRAFT a SENT)."""
    service = RetentionService(db)
    retention = await service.update_retention_status(
        retention_id, status_data, company_id
    )
    return DataResponse(
        data=RetentionResponse.model_validate(retention),
        message=f"Estado de retención actualizado a {status_data.status}",
    )


@router.delete("/{retention_id}")
async def delete_retention(
    retention_id: int,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_or_vendedor),
):
    """Eliminar una retención (solo si no está autorizada) y sus items."""
    service = RetentionService(db)
    await service.delete_retention(retention_id, company_id)
    return DataResponse(data=None, message="Retención eliminada exitosamente")
