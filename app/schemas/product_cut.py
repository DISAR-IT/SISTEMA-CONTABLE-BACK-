from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal
from datetime import datetime, date
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.product import ProductCutStatus


class ProductMinimal(BaseModel):
    id: int
    code: str
    name: str

    class Config:
        from_attributes = True


class WarehouseMinimal(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


class UserMinimal(BaseModel):
    id: int
    email: str
    full_name: str

    class Config:
        from_attributes = True


class ProductCutItemBase(BaseModel):
    product_id: int
    quantity: Decimal = Field(..., gt=0)


class ProductCutItemCreate(ProductCutItemBase):
    pass


class ProductCutItemResponse(ProductCutItemBase, IDMixin):
    product_cut_id: int
    product: Optional[ProductMinimal] = None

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


class ProductCutSearch(BaseModel):
    search: Optional[str] = None
    status: Optional[ProductCutStatus] = None
    origin_warehouse_id: Optional[int] = None
    destination_warehouse_id: Optional[int] = None
    created_by_id: Optional[int] = None
    authorized_by_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class ProductCutResponse(ProductCutBase, IDMixin, TimestampMixin, BaseSchema):
    status: ProductCutStatus
    created_by_id: int
    authorized_by_id: Optional[int] = None
    authorized_at: Optional[datetime] = None
    
    created_by: Optional[UserMinimal] = None
    authorized_by: Optional[UserMinimal] = None
    origin_warehouse: Optional[WarehouseMinimal] = None
    destination_warehouse: Optional[WarehouseMinimal] = None
    items: List[ProductCutItemResponse] = []

    class Config:
        from_attributes = True
