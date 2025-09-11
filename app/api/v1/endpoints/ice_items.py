from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.ice_item import ICEItemCreate, ICEItemUpdate, ICEItemResponse, ICEItemSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.services.ice_item_service import ICEItemService
from app.models.ice_item import RateType


router = APIRouter()


def ice_item_to_dict(item):
    return {
        "id": item.id,
        "code": item.code,
        "description": item.description,
        "rate_type": item.rate_type,
        "rate_value": item.rate_value,
        "effective_year": item.effective_year,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


@router.get("/", response_model=ListResponse[ICEItemResponse])
async def list_ice_items(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    effective_year: Optional[int] = Query(None, description="Filtrar por año de vigencia"),
    rate_type: Optional[RateType] = Query(None, description="Filtrar por tipo de tarifa"),
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ICEItemSearch(search=search, effective_year=effective_year, rate_type=rate_type) if (search or effective_year is not None or rate_type is not None) else None

    service = ICEItemService(db)
    items, total = await service.list_items(pagination, search_params)

    pages = (total + size - 1) // size
    responses = [ICEItemResponse.model_validate(ice_item_to_dict(item)) for item in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de ICE items obtenida")


@router.get("/{item_id}", response_model=DataResponse[ICEItemResponse])
async def get_ice_item(
    item_id: int,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    service = ICEItemService(db)
    item = await service.get_by_id(item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ICE Item no encontrado")
    return DataResponse(data=ICEItemResponse.model_validate(ice_item_to_dict(item)), message="ICE Item obtenido")


@router.post("/", response_model=DataResponse[ICEItemResponse])
async def create_ice_item(
    payload: ICEItemCreate,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ICEItemService(db)
        item = await service.create_item(payload)
        return DataResponse(data=ICEItemResponse.model_validate(ice_item_to_dict(item)), message="ICE Item creado exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.put("/{item_id}", response_model=DataResponse[ICEItemResponse])
async def update_ice_item(
    item_id: int,
    payload: ICEItemUpdate,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ICEItemService(db)
        item = await service.update_item(item_id, payload)
        return DataResponse(data=ICEItemResponse.model_validate(ice_item_to_dict(item)), message="ICE Item actualizado exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.delete("/{item_id}")
async def delete_ice_item(
    item_id: int,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    service = ICEItemService(db)
    await service.delete_item(item_id)
    return DataResponse(data=None, message="ICE Item eliminado exitosamente")


