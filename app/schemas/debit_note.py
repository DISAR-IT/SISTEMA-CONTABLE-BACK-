from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import date
from decimal import Decimal
from app.models.invoice import InvoiceStatus
from app.models.common import PaymentMethod
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class DebitNoteReasonBase(BaseModel):
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)
    subtotal: Decimal = Field(0, ge=0)
    iva_amount: Decimal = Field(0, ge=0)
    ice_amount: Decimal = Field(0, ge=0)
    irbpnr_amount: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(0, ge=0)
    ice_item_id: Optional[int] = Field(None, description="ID del ICE Item asociado (opcional)")


class DebitNoteReasonCreate(DebitNoteReasonBase):
    pass


class DebitNoteReasonResponse(DebitNoteReasonBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal

    class Config:
        from_attributes = True


class DebitNoteBase(BaseModel):
    invoice_id: int = Field(..., description="ID de la factura origen")
    client_id: int = Field(...)
    establishment_id: int = Field(...)
    invoice_number: str = Field(..., min_length=1, max_length=20)
    type_emission_invoice: str = Field(..., description="Tipo de emisión de la factura: fisico o electronico")
    payment_method: Optional[PaymentMethod] = None
    issue_date: date = Field(...)
    due_date: date = Field(...)
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[InvoiceStatus] = InvoiceStatus.DRAFT
    no_authorization: Optional[str] = Field(None, max_length=60)
    reason: Optional[str] = Field(None, description="Motivo de la nota de débito")

    subtotal_15: Decimal = Field(0, ge=0)
    subtotal_5: Decimal = Field(0, ge=0)
    subtotal_0: Decimal = Field(0, ge=0)
    subtotal_objeto: Decimal = Field(0, ge=0)
    subtotal_exento: Decimal = Field(0, ge=0)

    iva_amount_15: Decimal = Field(0, ge=0)
    iva_amount_5: Decimal = Field(0, ge=0)
    ice_amount: str = Field("0")
    irbpnr_amount: Decimal = Field(0, ge=0)

    discount_amount: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(0, ge=0)

    @validator('due_date')
    def validate_due_date(cls, v, values):
        if 'issue_date' in values and v < values['issue_date']:
            raise ValueError('La fecha de vencimiento no puede ser anterior a la fecha de emisión')
        return v

    @validator('type_emission_invoice')
    def validate_type_emission_invoice(cls, v):
        value = (v or '').strip().lower()
        allowed = {'fisico', 'electronico'}
        if value not in allowed:
            raise ValueError("type_emission_invoice debe ser 'fisico' o 'electronico'")
        return value


class DebitNoteCreate(DebitNoteBase):
    reasons: List[DebitNoteReasonCreate] = Field(..., min_items=1)


class DebitNoteUpdate(BaseModel):
    client_id: Optional[int] = None
    establishment_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    type_emission_invoice: Optional[str] = Field(None, description="Tipo de emisión de la factura: fisico o electronico")
    payment_method: Optional[PaymentMethod] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    no_authorization: Optional[str] = Field(None, max_length=60)
    reason: Optional[str] = None
    
    subtotal_15: Optional[Decimal] = Field(None, ge=0)
    subtotal_5: Optional[Decimal] = Field(None, ge=0)
    subtotal_0: Optional[Decimal] = Field(None, ge=0)
    subtotal_objeto: Optional[Decimal] = Field(None, ge=0)
    subtotal_exento: Optional[Decimal] = Field(None, ge=0)
    
    iva_amount_15: Optional[Decimal] = Field(None, ge=0)
    iva_amount_5: Optional[Decimal] = Field(None, ge=0)
    ice_amount: Optional[str] = Field(None)
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0)
    
    discount_amount: Optional[Decimal] = Field(None, ge=0)
    total_amount: Optional[Decimal] = Field(None, ge=0)

    @validator('type_emission_invoice')
    def validate_type_emission_invoice_update(cls, v):
        if v is None:
            return v
        value = (v or '').strip().lower()
        allowed = {'fisico', 'electronico'}
        if value not in allowed:
            raise ValueError("type_emission_invoice debe ser 'fisico' o 'electronico'")
        return value


class DebitNoteStatusUpdate(BaseModel):
    status: InvoiceStatus = Field(...)
    notes: Optional[str] = None


class DebitNoteResponse(DebitNoteBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    status: InvoiceStatus
    access_code: Optional[str] = None
    reasons: List[DebitNoteReasonResponse] = []
    client_name: Optional[str] = None

    class Config:
        from_attributes = True


