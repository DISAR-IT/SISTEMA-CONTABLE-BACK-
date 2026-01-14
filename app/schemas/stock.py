from typing import Optional, Literal, List
from decimal import Decimal
from pydantic import BaseModel, Field
from datetime import datetime, date


class ProductDetail(BaseModel):
    """Información detallada del producto"""
    id: int
    code: str
    name: str
    description: Optional[str] = None
    unit_price: Decimal
    unit_measure: str
    created_at: datetime

    class Config:
        from_attributes = True


class WarehouseDetail(BaseModel):
    """Información detallada de la bodega"""
    id: int
    name: str
    location: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ProductStockResponse(BaseModel):
    warehouse_id: int
    warehouse_name: str
    quantity: Decimal
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class StockMovementCreate(BaseModel):
    warehouse_id: int
    type: Literal["INPUT", "OUTPUT", "ADJUSTMENT", "TRANSFER"]
    quantity: Decimal
    reason: Optional[str] = None
    observation: Optional[str] = None  # Nuevo campo opcional
    reference_id: Optional[int] = None
    target_warehouse_id: Optional[int] = None  # Para transferencias


class StockMovementItem(BaseModel):
    product_id: int
    quantity: Decimal


class StockMovementBatchRequest(BaseModel):
    warehouse_id: int
    type: Literal["INPUT", "OUTPUT", "ADJUSTMENT", "TRANSFER"]
    reason: Optional[str] = None
    observation: Optional[str] = None  # Nuevo campo opcional
    reference_id: Optional[int] = None
    target_warehouse_id: Optional[int] = None  # Para transferencias
    items: List[StockMovementItem]


class StockMovementResponse(BaseModel):
    id: int
    product_id: int
    warehouse_id: Optional[int]
    type: str
    quantity: Decimal
    balance_after: Optional[Decimal]
    cost_unit: Optional[Decimal]
    cost_total: Optional[Decimal]
    reference: Optional[str] = None
    note: Optional[str] = None
    observation: Optional[str] = None
    type_adjustment: Optional[str] = None
    created_at: datetime
    product: Optional[ProductDetail] = None
    warehouse: Optional[WarehouseDetail] = None

    class Config:
        from_attributes = True


class StockAdjustmentRequest(BaseModel):
    warehouse_id: int
    new_stock: Decimal = Field(..., gt=0)
    reason: Optional[str] = None
    type_adjustment: Optional[str] = None  # Nuevo campo opcional
    observation: Optional[str] = None  # Nuevo campo opcional


class StockAdjustmentItem(BaseModel):
    product_id: int
    new_stock: Decimal = Field(..., gt=0)


class StockAdjustmentBatchRequest(BaseModel):
    warehouse_id: int
    reason: Optional[str] = None
    type_adjustment: Optional[str] = None
    observation: Optional[str] = None
    items: List[StockAdjustmentItem]


class KardexTotalResponse(BaseModel):
    """Respuesta del kardex total con información detallada de producto y bodega"""
    id: int
    product_id: int
    warehouse_id: Optional[int]
    type: str
    quantity: Decimal
    balance_after: Optional[Decimal]
    cost_unit: Optional[Decimal]
    cost_total: Optional[Decimal]
    reference: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime
    product: ProductDetail
    warehouse: Optional[WarehouseDetail] = None

    class Config:
        from_attributes = True


class KardexReportResponse(BaseModel):
    """Respuesta del reporte consolidado de kardex por producto y bodega"""
    product_id: int
    warehouse_id: Optional[int]
    total_entradas: Decimal  # Suma de INPUT
    total_salidas: Decimal   # Suma de OUTPUT
    total_ajustes: Decimal    # Suma de ADJUSTMENT
    stock_final: Decimal      # Stock final calculado (entradas - salidas + ajustes)
    product: ProductDetail
    warehouse: Optional[WarehouseDetail] = None

    class Config:
        from_attributes = True


class PriceTypeInfo(BaseModel):
    """Información de un tipo de precio"""
    id: int
    name: str
    price: Decimal
    currency: str

    class Config:
        from_attributes = True


class KardexReportWithPricesResponse(BaseModel):
    """Respuesta del reporte consolidado de kardex por producto y bodega con precios"""
    product_id: int
    warehouse_id: Optional[int]
    total_entradas: Decimal  # Suma de INPUT
    total_salidas: Decimal   # Suma de OUTPUT
    total_ajustes: Decimal    # Suma de ADJUSTMENT
    stock_final: Decimal      # Stock final calculado (entradas - salidas + ajustes)
    product: ProductDetail
    warehouse: Optional[WarehouseDetail] = None
    prices: List[PriceTypeInfo] = []  # Lista de precios por tipo de precio

    class Config:
        from_attributes = True


class WarehouseBalanceItem(BaseModel):
    """Item individual del reporte de saldos por bodega"""
    product_code: str
    product_name: str
    product_description: Optional[str] = None
    category_name: str
    initial_stock: Decimal
    inputs: Decimal
    outputs: Decimal
    final_stock: Decimal

    class Config:
        from_attributes = True


class WarehouseBalanceResponse(BaseModel):
    """Respuesta del reporte de saldos por bodega"""
    warehouse_id: int
    warehouse_name: str
    start_date: date
    end_date: date
    items: List[WarehouseBalanceItem]

    class Config:
        from_attributes = True
