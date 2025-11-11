from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from app.models.invoice import InvoiceStatus
from app.models.common import PaymentMethod


class PurchaseSettlementItemBase(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)
    
    subtotal: Decimal = Field(0, ge=0)
    iva_amount: Decimal = Field(0, ge=0)
    ice_amount: Decimal = Field(0, ge=0)
    irbpnr_amount: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(0, ge=0)


class PurchaseSettlementItemCreate(PurchaseSettlementItemBase):
    pass


class PurchaseSettlementItemUpdate(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    quantity: Optional[Decimal] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, ge=0)
    discount_percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    subtotal: Optional[Decimal] = Field(None, ge=0)
    iva_amount: Optional[Decimal] = Field(None, ge=0)
    ice_amount: Optional[Decimal] = Field(None, ge=0)
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0)
    total_amount: Optional[Decimal] = Field(None, ge=0)


class PurchaseSettlementItemResponse(PurchaseSettlementItemBase):
    id: int
    created_at: datetime


class PurchaseSettlementBase(BaseModel):
    supplier_id: int = Field(..., description="ID del proveedor")
    establishment_id: int = Field(..., description="ID del punto de emisión")
    invoice_number: str = Field(..., min_length=1, max_length=20)
    issue_date: date = Field(...)
    due_date: date = Field(...)
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[InvoiceStatus] = InvoiceStatus.DRAFT
    no_authorization: Optional[str] = Field(None, max_length=60)
    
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
    
    @validator('payment_date')
    def validate_payment_date(cls, v, values):
        if v and 'issue_date' in values and v < values['issue_date']:
            raise ValueError('La fecha de pago no puede ser anterior a la fecha de emisión')
        return v
    
    @validator('ice_amount', pre=True)
    def validate_ice_amount(cls, v):
        if v is None:
            return "0"
        return str(v)


class PurchaseSettlementCreate(PurchaseSettlementBase):
    items: List[PurchaseSettlementItemCreate] = Field(..., min_items=1)


class PurchaseSettlementUpdate(BaseModel):
    supplier_id: Optional[int] = None
    establishment_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    status: Optional[InvoiceStatus] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    no_authorization: Optional[str] = Field(None, max_length=60)
    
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
    
    @validator('ice_amount', pre=True)
    def validate_ice_amount(cls, v):
        if v is None:
            return None
        return str(v)


class PurchaseSettlementResponse(PurchaseSettlementBase):
    id: int
    company_id: int
    created_by_user_id: int
    status: InvoiceStatus
    access_code: Optional[str] = None
    items: List[PurchaseSettlementItemResponse] = []
    
    supplier_name: Optional[str] = None
    supplier: Optional[dict] = None
    created_by_user: Optional[dict] = None


class PurchaseSettlementSearch(BaseModel):
    search: Optional[str] = None
    supplier_id: Optional[int] = None
    status: Optional[InvoiceStatus] = None
    issue_date_from: Optional[date] = None
    issue_date_to: Optional[date] = None
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None
    is_paid: Optional[bool] = None
    is_overdue: Optional[bool] = None


class PurchaseSettlementStatusUpdate(BaseModel):
    status: InvoiceStatus = Field(...)
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    notes: Optional[str] = None


class PurchaseSettlementAuthorizationUpdate(BaseModel):
    no_authorization: Optional[str] = Field(None, max_length=60)


