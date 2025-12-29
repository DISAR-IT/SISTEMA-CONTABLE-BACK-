from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_admin_or_vendedor, get_optional_establishment_context
from app.schemas.common import DataResponse, ListResponse
from app.schemas.warehouse import WarehouseCreate, WarehouseResponse, WarehouseWithProductsResponse, WarehouseUpdate
from app.services.warehouse_service import WarehouseService
from app.core.exceptions import NotFoundException, ConflictException


router = APIRouter()


@router.post("/", response_model=DataResponse[WarehouseResponse])
async def create_warehouse(
    data: WarehouseCreate,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
):
    try:
        service = WarehouseService(db)
        result = await service.create_warehouse(company_id, data, point_emission_id)
        return DataResponse(data=result, message="Bodega creada correctamente")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/", response_model=ListResponse[WarehouseResponse])
async def get_warehouses(
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
):
    service = WarehouseService(db)
    items = await service.get_warehouses(company_id, point_emission_id)
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


@router.get("/with-products", response_model=ListResponse[WarehouseWithProductsResponse])
async def get_warehouses_with_products(
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
):
    service = WarehouseService(db)
    items = await service.get_warehouses_with_products(company_id, point_emission_id)
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


@router.put("/{warehouse_id}", response_model=DataResponse[WarehouseResponse])
async def update_warehouse(
    warehouse_id: int,
    data: WarehouseUpdate,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = WarehouseService(db)
        result = await service.update_warehouse(warehouse_id, company_id, data)
        return DataResponse(data=result, message="Bodega actualizada correctamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{warehouse_id}", response_model=DataResponse[bool])
async def delete_warehouse(
    warehouse_id: int,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = WarehouseService(db)
        await service.delete_warehouse(warehouse_id, company_id)
        return DataResponse(data=True, message="Bodega eliminada correctamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.patch("/{warehouse_id}/activate", response_model=DataResponse[WarehouseResponse])
async def activate_warehouse(
    warehouse_id: int,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = WarehouseService(db)
        result = await service.activate_warehouse(warehouse_id, company_id)
        return DataResponse(data=result, message="Bodega activada correctamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{warehouse_id}/deactivate", response_model=DataResponse[WarehouseResponse])
async def deactivate_warehouse(
    warehouse_id: int,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = WarehouseService(db)
        result = await service.deactivate_warehouse(warehouse_id, company_id)
        return DataResponse(data=result, message="Bodega desactivada correctamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
