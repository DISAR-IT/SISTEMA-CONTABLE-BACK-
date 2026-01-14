from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal
from datetime import datetime
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.product import ProductCutStatus


class ProductCutItemBase(BaseModel):
    product_id: int
    quantity: Decimal = Field(..., gt=0)


class ProductCutItemCreate(ProductCutItemBase):
    pass


class ProductCutItemResponse(ProductCutItemBase, IDMixin):
    product_cut_id: int
    product: Optional[dict] = None

    class Config:
        from_attributes = True


class ProductCutBase(BaseModel):
    origin_warehouse_id: int
    destination_warehouse_id: int
    observations: Optional[str] = None


class ProductCutCreate(ProductCutBase):
    items: List[ProductCutItemCreate]


class ProductCutUpdate(BaseModel):
    status: Optional[ProductCutStatus] = None
    origin_warehouse_id: Optional[int] = None
    destination_warehouse_id: Optional[int] = None
    items: Optional[List[ProductCutItemCreate]] = None
    observations: Optional[str] = None


class ProductCutResponse(ProductCutBase, IDMixin, TimestampMixin, BaseSchema):
    status: ProductCutStatus
    created_by_id: int
    authorized_by_id: Optional[int] = None
    authorized_at: Optional[datetime] = None
    
    created_by: Optional[dict] = None
    authorized_by: Optional[dict] = None
    origin_warehouse: Optional[dict] = None
    destination_warehouse: Optional[dict] = None
    items: List[ProductCutItemResponse] = []

    class Config:
        from_attributes = True
