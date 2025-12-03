from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class PriceTypeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: bool = True


class PriceTypeCreate(PriceTypeBase):
    pass


class PriceTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class PriceTypeResponse(PriceTypeBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    
    class Config:
        from_attributes = True


class ProductPriceBase(BaseModel):
    price_type_id: int
    price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", max_length=3)


class ProductPriceCreate(ProductPriceBase):
    pass


class ProductPriceUpdate(BaseModel):
    price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)


class ProductPriceResponse(ProductPriceBase, IDMixin, TimestampMixin, BaseSchema):
    product_id: int
    price_type: Optional[PriceTypeResponse] = None
    
    class Config:
        from_attributes = True


class ServicePriceBase(BaseModel):
    price_type_id: int
    price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", max_length=3)


class ServicePriceCreate(ServicePriceBase):
    pass


class ServicePriceUpdate(BaseModel):
    price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)


class ServicePriceResponse(ServicePriceBase, IDMixin, TimestampMixin, BaseSchema):
    service_id: int
    price_type: Optional[PriceTypeResponse] = None
    
    class Config:
        from_attributes = True

