from pydantic import BaseModel, Field
from typing import Optional
from decimal import Decimal
from app.schemas.common import IDMixin, TimestampMixin, BaseSchema

class RetentionTypeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(..., description="e.g., VAT, Income Tax")
    percentage: Decimal = Field(..., ge=0, le=100)
    sri_code: str = Field(..., min_length=1, max_length=20)
    point_emission_id: Optional[int] = None

class RetentionTypeCreate(RetentionTypeBase):
    pass

class RetentionTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    type: Optional[str] = None
    percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    sri_code: Optional[str] = None
    point_emission_id: Optional[int] = None

class RetentionTypeResponse(RetentionTypeBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
