from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_admin_or_vendedor
from app.schemas.common import DataResponse, ListResponse
from app.schemas.stock import ProductStockResponse, StockMovementCreate, StockMovementResponse, StockAdjustmentRequest
from app.services.inventory_service import InventoryService
from app.models.product import ProductStockMovement


router = APIRouter()


@router.post("/products/{product_id}/movement", response_model=DataResponse[ProductStockResponse])
async def create_stock_movement(
    product_id: int,
    data: StockMovementCreate,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = InventoryService(db)
    stock, warehouse_name = await service.register_stock_movement(company_id, data, product_id)
    response = ProductStockResponse(
        warehouse_id=stock.warehouse_id,
        warehouse_name=warehouse_name,
        quantity=stock.quantity,
        updated_at=stock.updated_at,
    )
    return DataResponse(data=response, message="Movimiento registrado correctamente")


@router.get("/products/{product_id}/kardex", response_model=ListResponse[StockMovementResponse])
async def get_kardex(
    product_id: int,
    warehouse_id: Optional[int] = None,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = InventoryService(db)
    results = await service.list_kardex(product_id, warehouse_id)
    items = [
        StockMovementResponse.model_validate(m) if isinstance(m, ProductStockMovement) else m
        for m in results
    ]
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


@router.get("/products/{product_id}/stocks", response_model=ListResponse[ProductStockResponse])
async def list_product_stocks(
    product_id: int,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = InventoryService(db)
    rows = await service.list_product_stocks(company_id, product_id)
    items = []
    for s, wh_name in rows:
        items.append(
            ProductStockResponse(
                warehouse_id=s.warehouse_id,
                warehouse_name=wh_name or "",
                quantity=s.quantity,
                updated_at=s.updated_at,
            )
        )
    total = len(items)
    return ListResponse(data=items, total=total, page=1, size=total, pages=1)


@router.post("/products/{product_id}/adjustment", response_model=DataResponse[ProductStockResponse])
async def adjust_product_stock(
    product_id: int,
    body: StockAdjustmentRequest,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = InventoryService(db)
    stock, warehouse_name = await service.adjust_stock_to(company_id, product_id, body.warehouse_id, body.new_stock, body.reason)
    response = ProductStockResponse(
        warehouse_id=stock.warehouse_id,
        warehouse_name=warehouse_name,
        quantity=stock.quantity,
        updated_at=stock.updated_at,
    )
    return DataResponse(data=response, message="Ajuste de inventario aplicado correctamente")


