from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from app.models.invoice import InvoiceStatus, PaymentMethod
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class InvoiceItemBase(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)


class InvoiceItemCreate(InvoiceItemBase):
    pass


class InvoiceItemUpdate(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    quantity: Optional[Decimal] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, ge=0)
    discount_percentage: Optional[Decimal] = Field(None, ge=0, le=100)


class InvoiceItemResponse(InvoiceItemBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class InvoiceBase(BaseModel):
    client_id: int = Field(..., description="ID del cliente")
    invoice_number: str = Field(..., min_length=1, max_length=20)
    issue_date: date = Field(..., description="Fecha de emisión")
    due_date: date = Field(..., description="Fecha de vencimiento")
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    
    @validator('due_date')
    def validate_due_date(cls, v, values):
        if 'issue_date' in values and v < values['issue_date']:
            raise ValueError('La fecha de vencimiento no puede ser anterior a la fecha de emisión')
        return v
    
    @validator('payment_date')
    def validate_payment_date(cls, v, values):
        if v and 'issue_date' in values and v < values['issue_date']:
            raise ValueError('La fecha de pago no puede ser anterior a la fecha de emisión')
        return v


class InvoiceCreate(InvoiceBase):
    items: List[InvoiceItemCreate] = Field(..., min_items=1, description="Items de la factura")


class InvoiceUpdate(BaseModel):
    client_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    status: Optional[InvoiceStatus] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None


class InvoiceResponse(InvoiceBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    status: InvoiceStatus
    items: List[InvoiceItemResponse] = []
    
    # Información del cliente
    client: Optional[dict] = None
    
    # Información del usuario que creó la factura
    created_by_user: Optional[dict] = None
    
    @property
    def is_paid(self) -> bool:
        return self.status == InvoiceStatus.PAID
    
    @property
    def is_cancelled(self) -> bool:
        return self.status == InvoiceStatus.CANCELLED
    
    @property
    def is_overdue(self) -> bool:
        from datetime import date
        return self.status not in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED] and self.due_date < date.today()
    
    class Config:
        from_attributes = True


class InvoiceSearch(BaseModel):
    search: Optional[str] = None
    client_id: Optional[int] = None
    status: Optional[InvoiceStatus] = None
    issue_date_from: Optional[date] = None
    issue_date_to: Optional[date] = None
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None
    is_paid: Optional[bool] = None
    is_overdue: Optional[bool] = None


class InvoiceStatusUpdate(BaseModel):
    status: InvoiceStatus = Field(..., description="Nuevo estado de la factura")
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None
