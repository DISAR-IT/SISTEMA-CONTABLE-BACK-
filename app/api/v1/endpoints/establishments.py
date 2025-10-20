from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from app.api.deps import get_db, require_admin_or_vendedor, get_company_context
from app.models.user import User
from app.schemas.establishment import EstablishmentCreate, EstablishmentUpdate, EstablishmentResponse
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.services.establishment_service import EstablishmentService

router = APIRouter()


@router.get("/", response_model=ListResponse[EstablishmentResponse])
async def list_establishments(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size)
    service = EstablishmentService(db)
    items, total = await service.get_list(company_id, pagination)
    pages = (total + size - 1) // size
    return ListResponse(
        data=[EstablishmentResponse.model_validate(x) for x in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de establecimientos obtenida"
    )


@router.get("/{establishment_id}", response_model=DataResponse[EstablishmentResponse])
async def get_establishment(
    establishment_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = EstablishmentService(db)
    item = await service.get_by_id(establishment_id, company_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Establecimiento no encontrado")
    return DataResponse(data=EstablishmentResponse.model_validate(item), message="Establecimiento obtenido")


@router.post("/", response_model=DataResponse[EstablishmentResponse])
async def create_establishment(
    payload: EstablishmentCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = EstablishmentService(db)
    item = await service.create(company_id, payload.model_dump(exclude_unset=True))
    return DataResponse(data=EstablishmentResponse.model_validate(item), message="Establecimiento creado")


@router.put("/{establishment_id}", response_model=DataResponse[EstablishmentResponse])
async def update_establishment(
    establishment_id: int,
    payload: EstablishmentUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = EstablishmentService(db)
    item = await service.update(establishment_id, company_id, payload.model_dump(exclude_unset=True))
    return DataResponse(data=EstablishmentResponse.model_validate(item), message="Establecimiento actualizado")


@router.delete("/{establishment_id}")
async def delete_establishment(
    establishment_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = EstablishmentService(db)
    await service.delete(establishment_id, company_id)
    return DataResponse(data=None, message="Establecimiento eliminado")
