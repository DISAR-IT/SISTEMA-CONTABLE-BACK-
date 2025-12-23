from typing import Optional
from pydantic import BaseModel
from datetime import datetime
from typing import List
from decimal import Decimal


class WarehouseBase(BaseModel):
    name: str
    location: Optional[str] = None
    is_active: bool = True


class WarehouseCreate(WarehouseBase):
    pass


class WarehouseUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    is_active: Optional[bool] = None


class WarehouseResponse(WarehouseBase):
    id: int
    company_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class WarehouseProductSummary(BaseModel):
    id: int
    code: str
    name: str
    stock: Decimal
    unit_price: Decimal
    apply_iva: bool


class WarehouseWithProductsResponse(BaseModel):
    id: int
    name: str
    products: List[WarehouseProductSummary]

    class Config:
        from_attributes = True


