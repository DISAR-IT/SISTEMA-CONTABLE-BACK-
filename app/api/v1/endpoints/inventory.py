
from typing import Optional, List
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.api.deps import get_db, get_company_context, require_admin_or_vendedor, get_current_active_seller, get_optional_establishment_context, get_establishment_context
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.schemas.stock import (
    ProductStockResponse, 
    StockMovementCreate, 
    StockMovementBatchRequest,
    StockMovementResponse, 
    StockAdjustmentRequest,
    StockAdjustmentBatchRequest,
    KardexTotalResponse,
    KardexReportResponse,
    KardexReportWithPricesResponse,
    ProductDetail,
    WarehouseDetail,
    PriceTypeInfo,
    WarehouseBalanceResponse
)
from app.models.seller import Seller
from app.models.user import User
from app.services.inventory_service import InventoryService
from app.models.product import ProductStockMovement, StockMovementType


router = APIRouter()


def stock_movement_to_dict(movement, product=None, warehouse=None):
    """Convertir movimiento de stock a diccionario para la respuesta"""
    # Construir ProductDetail con todos los campos requeridos
    product_detail = None
    if product:
        product_detail = {
            "id": product.id,
            "code": product.code,
            "name": product.name,
            "description": product.description,
            "unit_price": product.unit_price,
            "unit_measure": product.unit_measure,
            "created_at": product.created_at,
        }
    
    # Construir WarehouseDetail con todos los campos requeridos
    warehouse_detail = None
    if warehouse:
        warehouse_detail = {
            "id": warehouse.id,
            "name": warehouse.name,
            "location": warehouse.location,
            "is_active": warehouse.is_active,
            "created_at": warehouse.created_at,
        }
    
    return {
        "id": movement.id,
        "product_id": movement.product_id,
        "warehouse_id": movement.warehouse_id,
        "type": movement.type.value if hasattr(movement.type, 'value') else str(movement.type),
        "quantity": movement.quantity,
        "balance_after": movement.balance_after,
        "cost_unit": movement.cost_unit,
        "cost_total": movement.cost_total,
        "reference": movement.reference,
        "note": movement.note,
        "observation": getattr(movement, 'observation', None),
        "type_adjustment": getattr(movement, 'type_adjustment', None),
        "created_at": movement.created_at,
        "product": product_detail,
        "warehouse": warehouse_detail,
    }


@router.post("/products/{product_id}/movement", response_model=DataResponse[ProductStockResponse])
async def create_stock_movement(
    product_id: int,
    data: StockMovementCreate,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    emission_point_id: int = Depends(get_establishment_context),
):
    service = InventoryService(db)
    # create_stock_movement now uses data directly which has observation
    stock, warehouse_name = await service.register_stock_movement(company_id, data, product_id, commit=True, point_emission_id=emission_point_id)
    response = ProductStockResponse(
        warehouse_id=stock.warehouse_id,
        warehouse_name=warehouse_name,
        quantity=stock.quantity,
        updated_at=stock.updated_at,
    )
    return DataResponse(data=response, message="Movimiento registrado correctamente")


@router.post("/products/movements", response_model=DataResponse[List[dict]])
async def create_stock_movements_batch(
    data: StockMovementBatchRequest,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    emission_point_id: int = Depends(get_establishment_context),
):
    service = InventoryService(db)
    results = await service.register_stock_movements_batch(company_id, data, emission_point_id)
    return DataResponse(data=results, message="Movimientos registrados correctamente")


@router.get("/products/{product_id}/kardex", response_model=ListResponse[StockMovementResponse])
async def get_kardex(
    product_id: int,
    warehouse_id: Optional[int] = None,
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = InventoryService(db)
    results = await service.list_kardex(product_id, warehouse_id)
    # Procesar movimientos usando la función helper
    items = [
        StockMovementResponse.model_validate(
            stock_movement_to_dict(
                m,
                product=getattr(m, 'product', None),
                warehouse=getattr(m, 'warehouse', None)
            )
        )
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
    emission_point_id: int = Depends(get_establishment_context),
):
    service = InventoryService(db)
    stock, warehouse_name = await service.adjust_stock_to(
        company_id=company_id, 
        product_id=product_id, 
        warehouse_id=body.warehouse_id, 
        new_stock=body.new_stock, 
        reason=body.reason,
        type_adjustment=body.type_adjustment,
        observation=body.observation,
        point_emission_id=emission_point_id
    )
    response = ProductStockResponse(
        warehouse_id=stock.warehouse_id,
        warehouse_name=warehouse_name,
        quantity=stock.quantity,
        updated_at=stock.updated_at,
    )
    return DataResponse(data=response, message="Ajuste de inventario aplicado correctamente")


@router.post("/products/adjustments", response_model=DataResponse[List[dict]])
async def create_stock_adjustments_batch(
    data: StockAdjustmentBatchRequest,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
    emission_point_id: int = Depends(get_establishment_context),
):
    service = InventoryService(db)
    results = await service.register_adjustments_batch(company_id, data, emission_point_id)
    return DataResponse(data=results, message="Ajustes registrados correctamente")


@router.get("/movements", response_model=ListResponse[StockMovementResponse])
async def list_stock_movements(
    warehouse_id: Optional[int] = Query(None, description="Filtrar por ID de bodega"),
    product_id: Optional[int] = Query(None, description="Filtrar por ID de producto"),
    movement_type: Optional[StockMovementType] = Query(None, description="Filtrar por tipo de movimiento"),
    start_date: Optional[date] = Query(None, description="Fecha inicial"),
    end_date: Optional[date] = Query(None, description="Fecha final"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Listar movimientos de stock con filtros.
    """
    service = InventoryService(db)
    
    # Convertir movement_type enum a string si existe
    type_movement_str = movement_type.value if movement_type else None
    
    movements, total = await service.list_all_movements(
        company_id=company_id,
        page=page,
        size=size,
        warehouse_id=warehouse_id,
        product_id=product_id,
        type_movement=type_movement_str,
        fecha_desde=start_date,
        fecha_hasta=end_date,
        point_emission_id=emission_point_id
    )
    
    pages = (total + size - 1) // size
    
    # Procesar tuplas (ProductStockMovement, Product, Warehouse) usando la función helper
    movement_responses = [
        StockMovementResponse.model_validate(stock_movement_to_dict(movement, product, warehouse))
        for movement, product, warehouse in movements
    ]
    
    return ListResponse(
        data=movement_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Listado de movimientos obtenido"
    )    


@router.get("/kardex-total", response_model=ListResponse[KardexReportResponse])
async def get_kardex_total(
    warehouse_ids: Optional[List[int]] = Query(None, description="Lista de IDs de bodegas para filtrar"),
    product_ids: Optional[List[int]] = Query(None, description="Lista de IDs de productos para filtrar"),
    fecha_desde: Optional[date] = Query(None, description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha de fin (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Obtiene un reporte consolidado del kardex total de todos los productos por bodega.
    Muestra totales de entradas, salidas, ajustes y stock final por producto y bodega.
    
    Filtros disponibles:
    - warehouse_ids: Si no se envía, muestra todas las bodegas. Si se envía, filtra solo por esas bodegas.
    - product_ids: Si no se envía, muestra todos los productos. Si se envía, filtra solo por esos productos.
    - fecha_desde/fecha_hasta: Filtra movimientos por rango de fechas.
    """
    service = InventoryService(db)
    results = await service.get_kardex_report(
        company_id=company_id,
        warehouse_ids=warehouse_ids,
        product_ids=product_ids,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        point_emission_id=emission_point_id,
    )
    
    # Convertir los resultados a la respuesta con información detallada
    items = []
    for product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse in results:
        # Construir ProductDetail
        product_detail = ProductDetail(
            id=product.id,
            code=product.code,
            name=product.name,
            description=product.description,
            unit_price=product.unit_price,
            unit_measure=product.unit_measure,
            created_at=product.created_at,
        )
        
        # Construir WarehouseDetail si existe
        warehouse_detail = None
        if warehouse:
            warehouse_detail = WarehouseDetail(
                id=warehouse.id,
                name=warehouse.name,
                location=warehouse.location,
                is_active=warehouse.is_active,
                created_at=warehouse.created_at,
            )
        
        # Construir KardexReportResponse
        kardex_item = KardexReportResponse(
            product_id=product_id,
            warehouse_id=warehouse_id,
            total_entradas=total_entradas,
            total_salidas=total_salidas,
            total_ajustes=total_ajustes,
            stock_final=stock_final,
            product=product_detail,
            warehouse=warehouse_detail,
        )
        items.append(kardex_item)
    
    # Paginación
    total = len(items)
    start = (page - 1) * size
    end = start + size
    paginated_items = items[start:end]
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=paginated_items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Reporte de kardex obtenido exitosamente"
    )


@router.get("/kardex-total-with-prices", response_model=ListResponse[KardexReportWithPricesResponse])
async def get_kardex_total_with_prices(
    warehouse_ids: Optional[List[int]] = Query(None, description="Lista de IDs de bodegas para filtrar"),
    product_ids: Optional[List[int]] = Query(None, description="Lista de IDs de productos para filtrar"),
    fecha_desde: Optional[date] = Query(None, description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha de fin (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    current_seller: Seller = Depends(get_current_active_seller),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Obtiene un reporte consolidado del kardex total de todos los productos por bodega con precios.
    Similar a kardex-total pero incluye los precios configurados por tipo de precio (type_prices).
    Este endpoint está diseñado para vendedores.
    
    Filtros disponibles:
    - warehouse_ids: Si no se envía, muestra todas las bodegas. Si se envía, filtra solo por esas bodegas.
    - product_ids: Si no se envía, muestra todos los productos. Si se envía, filtra solo por esos productos.
    - fecha_desde/fecha_hasta: Filtra movimientos por rango de fechas.
    """
    company_id = current_seller.company_id
    service = InventoryService(db)
    results = await service.get_kardex_report_with_prices(
        company_id=company_id,
        warehouse_ids=warehouse_ids,
        product_ids=product_ids,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        point_emission_id=emission_point_id,
    )
    
    # Convertir los resultados a la respuesta con información detallada y precios
    items = []
    for product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse, prices_list in results:
        # Construir ProductDetail
        product_detail = ProductDetail(
            id=product.id,
            code=product.code,
            name=product.name,
            description=product.description,
            unit_price=product.unit_price,
            unit_measure=product.unit_measure,
            created_at=product.created_at,
        )
        
        # Construir WarehouseDetail si existe
        warehouse_detail = None
        if warehouse:
            warehouse_detail = WarehouseDetail(
                id=warehouse.id,
                name=warehouse.name,
                location=warehouse.location,
                is_active=warehouse.is_active,
                created_at=warehouse.created_at,
            )
        
        # Construir lista de precios
        prices_info = [
            PriceTypeInfo(
                id=price["id"],
                name=price["name"],
                price=price["price"],
                currency=price["currency"]
            )
            for price in prices_list
        ]
        
        # Construir KardexReportWithPricesResponse
        kardex_item = KardexReportWithPricesResponse(
            product_id=product_id,
            warehouse_id=warehouse_id,
            total_entradas=total_entradas,
            total_salidas=total_salidas,
            total_ajustes=total_ajustes,
            stock_final=stock_final,
            product=product_detail,
            warehouse=warehouse_detail,
            prices=prices_info,
        )
        items.append(kardex_item)
    
    # Paginación
    total = len(items)
    start = (page - 1) * size
    end = start + size
    paginated_items = items[start:end]
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=paginated_items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Reporte de kardex con precios obtenido exitosamente"
    )


@router.get("/kardex-total-by-warehouse-name", response_model=ListResponse[KardexReportWithPricesResponse])
async def get_kardex_total_by_warehouse_name(
    warehouse_name: Optional[str] = Query(None, description="Nombre de la bodega para filtrar (búsqueda parcial)"),
    product_ids: Optional[List[int]] = Query(None, description="Lista de IDs de productos para filtrar"),
    fecha_desde: Optional[date] = Query(None, description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha de fin (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    current_seller: Seller = Depends(get_current_active_seller),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Obtiene un reporte consolidado del kardex total de todos los productos por bodega con precios,
    filtrando por nombre de bodega.
    Este endpoint está diseñado para vendedores y permite buscar bodegas por nombre.
    
    Filtros disponibles:
    - warehouse_name: Nombre de la bodega para filtrar (búsqueda parcial, case-insensitive). Si no se envía, muestra todas las bodegas.
    - product_ids: Si no se envía, muestra todos los productos. Si se envía, filtra solo por esos productos.
    - fecha_desde/fecha_hasta: Filtra movimientos por rango de fechas.
    """
    company_id = current_seller.company_id
    service = InventoryService(db)
    results = await service.get_kardex_report_with_prices_by_warehouse_name(
        company_id=company_id,
        warehouse_name=warehouse_name,
        product_ids=product_ids,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        point_emission_id=emission_point_id,
    )
    
    # Convertir los resultados a la respuesta con información detallada y precios
    items = []
    for product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse, prices_list in results:
        # Construir ProductDetail
        product_detail = ProductDetail(
            id=product.id,
            code=product.code,
            name=product.name,
            description=product.description,
            unit_price=product.unit_price,
            unit_measure=product.unit_measure,
            created_at=product.created_at,
        )
        
        # Construir WarehouseDetail si existe
        warehouse_detail = None
        if warehouse:
            warehouse_detail = WarehouseDetail(
                id=warehouse.id,
                name=warehouse.name,
                location=warehouse.location,
                is_active=warehouse.is_active,
                created_at=warehouse.created_at,
            )
        
        # Construir lista de precios
        prices_info = [
            PriceTypeInfo(
                id=price["id"],
                name=price["name"],
                price=price["price"],
                currency=price["currency"]
            )
            for price in prices_list
        ]
        
        # Construir KardexReportWithPricesResponse
        kardex_item = KardexReportWithPricesResponse(
            product_id=product_id,
            warehouse_id=warehouse_id,
            total_entradas=total_entradas,
            total_salidas=total_salidas,
            total_ajustes=total_ajustes,
            stock_final=stock_final,
            product=product_detail,
            warehouse=warehouse_detail,
            prices=prices_info,
        )
        items.append(kardex_item)
    
    # Paginación
    total = len(items)
    start = (page - 1) * size
    end = start + size
    paginated_items = items[start:end]
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=paginated_items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Reporte de kardex con precios obtenido exitosamente"
    )



@router.delete("/movements/{movement_id}", response_model=DataResponse[bool])
async def delete_stock_movement(
    movement_id: int,
    current_user = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Eliminar un movimiento de stock y revertir cambios de inventario.
    Solo revierte stocks para entradas y salidas simples.
    """
    service = InventoryService(db)
    await service.delete_stock_movement(company_id, movement_id)
    return DataResponse(data=True, message="Movimiento eliminado y stock revertido correctamente")
@router.get("/balance-report", response_model=DataResponse[WarehouseBalanceResponse])
async def get_warehouse_balance_report(
    warehouse_id: int = Query(..., description="ID de la bodega"),
    start_date: date = Query(..., description="Fecha inicial (YYYY-MM-DD)"),
    end_date: date = Query(..., description="Fecha final (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Obtiene un reporte detallado de saldos por bodega en un rango de fechas.
    Incluye stock inicial, ingresos, egresos y stock final por producto.
    """
    service = InventoryService(db)
    
    # Obtener nombre de la bodega para la respuesta
    from app.models.warehouse import Warehouse
    warehouse_res = await db.execute(select(Warehouse).where(Warehouse.id == warehouse_id, Warehouse.company_id == company_id))
    warehouse = warehouse_res.scalar_one_or_none()
    if not warehouse:
        return DataResponse(success=False, message="Bodega no encontrada", data=None)

    items = await service.get_warehouse_balance_report(
        company_id=company_id,
        warehouse_id=warehouse_id,
        start_date=start_date,
        end_date=end_date,
        point_emission_id=emission_point_id
    )
    
    response = WarehouseBalanceResponse(
        warehouse_id=warehouse_id,
        warehouse_name=warehouse.name,
        start_date=start_date,
        end_date=end_date,
        items=items
    )
    
    return DataResponse(data=response, message="Reporte de saldos obtenido exitosamente")
