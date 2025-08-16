from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal
from datetime import date
from app.models.invoice import InvoiceStatus, PaymentMethod
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class InvoiceItemBase(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)
    subtotal: Decimal = Field(..., ge=0)
    iva_amount: Decimal = Field(0, ge=0)
    ice_amount: Decimal = Field(0, ge=0)
    irbpnr_amount: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(..., ge=0)


class InvoiceItemCreate(InvoiceItemBase):
    pass


class InvoiceItemResponse(InvoiceItemBase, IDMixin, BaseSchema):
    invoice_id: int


class InvoiceBase(BaseModel):
    client_id: int
    issue_date: date
    due_date: date
    payment_date: Optional[date] = None
    subtotal: Decimal = Field(0, ge=0)
    iva_amount: Decimal = Field(0, ge=0)
    ice_amount: Decimal = Field(0, ge=0)
    irbpnr_amount: Decimal = Field(0, ge=0)
    discount_amount: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(0, ge=0)
    status: InvoiceStatus = InvoiceStatus.DRAFT
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None


class InvoiceCreate(InvoiceBase):
    items: List[InvoiceItemCreate]


class InvoiceUpdate(BaseModel):
    client_id: Optional[int] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    subtotal: Optional[Decimal] = Field(None, ge=0)
    iva_amount: Optional[Decimal] = Field(None, ge=0)
    ice_amount: Optional[Decimal] = Field(None, ge=0)
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0)
    discount_amount: Optional[Decimal] = Field(None, ge=0)
    total_amount: Optional[Decimal] = Field(None, ge=0)
    status: Optional[InvoiceStatus] = None
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None


class InvoiceResponse(InvoiceBase, IDMixin, TimestampMixin, BaseSchema):
    invoice_number: str
    created_by_user_id: int
    items: List[InvoiceItemResponse] = []


class InvoiceSearch(BaseModel):
    search: Optional[str] = None
    client_id: Optional[int] = None
    status: Optional[InvoiceStatus] = None
    payment_method: Optional[PaymentMethod] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
