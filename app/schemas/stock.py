from typing import Optional, Literal
from decimal import Decimal
from pydantic import BaseModel
from datetime import datetime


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
    reference_id: Optional[int] = None
    target_warehouse_id: Optional[int] = None  # Para transferencias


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
    created_at: datetime

    class Config:
        from_attributes = True


class StockAdjustmentRequest(BaseModel):
    warehouse_id: int
    new_stock: Decimal
    reason: Optional[str] = None


