from pydantic import BaseModel, Field
from typing import Optional
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.ice_item import RateType


class ICEItemBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    description: str = Field(..., min_length=1, max_length=255)
    rate_type: RateType
    rate_value: Decimal = Field(..., ge=0)
    effective_year: int = Field(..., ge=1900, le=2100)


class ICEItemCreate(ICEItemBase):
    pass


class ICEItemUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, min_length=1, max_length=255)
    rate_type: Optional[RateType] = None
    rate_value: Optional[Decimal] = Field(None, ge=0)
    effective_year: Optional[int] = Field(None, ge=1900, le=2100)


class ICEItemResponse(ICEItemBase, IDMixin, TimestampMixin, BaseSchema):
    class Config:
        from_attributes = True


class ICEItemSearch(BaseModel):
    search: Optional[str] = None
    effective_year: Optional[int] = None
    rate_type: Optional[RateType] = None


