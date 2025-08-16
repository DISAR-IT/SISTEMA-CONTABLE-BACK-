from pydantic import BaseModel, Field
from typing import Optional
from decimal import Decimal
from app.models.service import ServiceCategory
from app.models.common import TaxType
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class ServiceBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    category: ServiceCategory
    unit_price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", max_length=3)
    apply_iva: bool = True
    apply_ice: bool = False
    apply_irbpnr: bool = False
    tax_type: TaxType = TaxType.FIFTEEN
    is_active: bool = True
    requires_approval: bool = False


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    category: Optional[ServiceCategory] = None
    unit_price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    apply_iva: Optional[bool] = None
    apply_ice: Optional[bool] = None
    apply_irbpnr: Optional[bool] = None
    tax_type: Optional[TaxType] = None
    is_active: Optional[bool] = None
    requires_approval: Optional[bool] = None


class ServiceResponse(ServiceBase, IDMixin, TimestampMixin, BaseSchema):
    pass


class ServiceSearch(BaseModel):
    search: Optional[str] = None
    category: Optional[ServiceCategory] = None
    is_active: Optional[bool] = None
