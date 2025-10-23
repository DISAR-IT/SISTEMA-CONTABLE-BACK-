from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.sales_note import SalesNoteStatus


class SalesNoteItemBase(BaseModel):
    product_id: int
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount: Decimal = Field(0, ge=0)
    tax_value: Decimal = Field(0, ge=0)
    total: Decimal = Field(..., ge=0)


class SalesNoteItemCreate(SalesNoteItemBase):
    pass


class SalesNoteItemResponse(SalesNoteItemBase, IDMixin, BaseSchema):
    created_at: datetime


class SalesNoteBase(BaseModel):
    client_id: int
    establishment_id: int
    emission_date: date
    subtotal: Decimal = Field(0, ge=0)
    tax: Decimal = Field(0, ge=0)
    total: Decimal = Field(0, ge=0)
    status: SalesNoteStatus = SalesNoteStatus.DRAFT
    observation: Optional[str] = None
    items: List[SalesNoteItemCreate] = Field(default_factory=list)


class SalesNoteCreate(SalesNoteBase):
    pass


class SalesNoteUpdate(BaseModel):
    client_id: Optional[int] = None
    establishment_id: Optional[int] = None
    emission_date: Optional[date] = None
    subtotal: Optional[Decimal] = Field(None, ge=0)
    tax: Optional[Decimal] = Field(None, ge=0)
    total: Optional[Decimal] = Field(None, ge=0)
    status: Optional[SalesNoteStatus] = None
    observation: Optional[str] = None
    items: Optional[List[SalesNoteItemCreate]] = None


class SalesNoteStatusUpdate(BaseModel):
    status: SalesNoteStatus


class SalesNoteResponse(SalesNoteBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    client_name: Optional[str] = None
    items: List[SalesNoteItemResponse] = Field(default_factory=list)


