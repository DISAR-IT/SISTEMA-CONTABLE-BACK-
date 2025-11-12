from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_admin_or_vendedor
from app.schemas.common import DataResponse, ListResponse
from app.schemas.warehouse import WarehouseCreate, WarehouseResponse, WarehouseWithProductsResponse
from app.services.warehouse_service import WarehouseService


router = APIRouter()


@router.post("/", response_model=DataResponse[WarehouseResponse])
async def create_warehouse(
    data: WarehouseCreate,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = WarehouseService(db)
    result = await service.create_warehouse(company_id, data)
    return DataResponse(data=result, message="Bodega creada correctamente")


@router.get("/", response_model=ListResponse[WarehouseResponse])
async def list_warehouses(
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = WarehouseService(db)
    items = await service.list_warehouses(company_id)
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


@router.get("/with-products", response_model=ListResponse[WarehouseWithProductsResponse])
async def list_warehouses_with_products(
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = WarehouseService(db)
    items = await service.list_warehouses_with_products(company_id)
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


