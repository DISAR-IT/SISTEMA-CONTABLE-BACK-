from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import date
from decimal import Decimal
from app.models.invoice import InvoiceStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class DocumentInfo(BaseModel):
    """Información del documento origen (factura o nota de venta)"""
    id: int = Field(..., description="ID del documento")
    type: str = Field(..., description="Tipo de documento: 'invoice' o 'sales_note'")
    
    @validator('type')
    def validate_document_type(cls, v):
        value = (v or '').strip().lower()
        # Aceptar tanto "sales_note" como "note_sales" del frontend
        if value == "note_sales":
            value = "sales_note"
        allowed = {'invoice', 'sales_note'}
        if value not in allowed:
            raise ValueError("document.type debe ser 'invoice' o 'sales_note'")
        return value


class CreditNoteItemBase(BaseModel):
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
    paga_iva: Optional[bool] = Field(None, description="Si el item paga IVA")
    iva_percentage: Optional[Decimal] = Field(None, description="Porcentaje de IVA")


class CreditNoteItemCreate(CreditNoteItemBase):
    pass


class CreditNoteItemResponse(CreditNoteItemBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal

    class Config:
        from_attributes = True


class CreditNoteBase(BaseModel):
    document: DocumentInfo = Field(..., description="Documento origen (factura o nota de venta)")
    client_id: int = Field(...)
    invoice_number: str = Field(..., min_length=1, max_length=20, description="Número del documento origen")
    tipo_nc: str = Field(..., description="Tipo de nota de crédito: 'valorada', etc.")
    type_emission_invoice: str = Field(..., description="Tipo de emisión de la factura: fisico o electronico")
    issue_date: date = Field(...)
    due_date: date = Field(...)
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[InvoiceStatus] = InvoiceStatus.AUTHORIZED  # Por defecto autorizada
    no_authorization: Optional[str] = Field(None, max_length=60)
    reason: Optional[str] = Field(None, description="Motivo de la nota de crédito")
    payment_method: Optional[str] = Field(None, description="Método de pago")

    subtotal_15: Decimal = Field(0, ge=0)
    subtotal_5: Decimal = Field(0, ge=0)
    subtotal_0: Decimal = Field(0, ge=0)
    subtotal_objeto: Decimal = Field(0, ge=0)
    subtotal_exento: Decimal = Field(0, ge=0)
    subtotal_sin_impuestos: Decimal = Field(0, ge=0)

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


class CreditNoteCreate(CreditNoteBase):
    items: List[CreditNoteItemCreate] = Field(..., min_items=1)


class CreditNoteUpdate(BaseModel):
    client_id: Optional[int] = None
    establishment_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    type_emission_invoice: Optional[str] = Field(None, description="Tipo de emisión de la factura: fisico o electronico")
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


class CreditNoteStatusUpdate(BaseModel):
    status: InvoiceStatus = Field(...)
    notes: Optional[str] = None


class CreditNoteResponse(IDMixin, TimestampMixin, BaseSchema):
    """Response sin document (solo para crear), pero con document_info"""
    company_id: int
    created_by_user_id: int
    credit_note_number: str
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    document_type: str
    document_number: str
    invoice_number: str  # Compatibilidad
    tipo_nc: str
    type_emission_invoice: str
    client_id: int
    client_name: Optional[str] = None
    establishment_id: int
    status: InvoiceStatus
    access_code: Optional[str] = None
    no_authorization: Optional[str] = None
    reason: Optional[str] = None
    issue_date: date
    due_date: date
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    payment_method: Optional[str] = None
    
    subtotal_15: Decimal
    subtotal_5: Decimal
    subtotal_0: Decimal
    subtotal_objeto: Decimal
    subtotal_exento: Decimal
    subtotal_sin_impuestos: Decimal
    
    iva_amount_15: Decimal
    iva_amount_5: Decimal
    iva_total: Optional[Decimal] = Field(None, description="Total de IVA (15% + 5%)")
    iva_percentage: Optional[Decimal] = Field(None, description="Porcentaje de IVA aplicado")
    ice_amount: str
    irbpnr_amount: Decimal
    
    discount_amount: Decimal
    total_amount: Decimal
    
    # Campos adicionales para el listado
    document_info: Optional[dict] = None  # Información del documento origen
    liquidado: Optional[Decimal] = Field(None, description="Valor total liquidado")
    por_liquidar: Optional[Decimal] = Field(None, description="Saldo por liquidar")
    authorization_date: Optional[date] = Field(None, description="Fecha de autorización")
    
    items: List[CreditNoteItemResponse] = []
    
    # Información adicional
    client: Optional[dict] = None
    created_by_user: Optional[dict] = None
    invoice: Optional[dict] = None
    sales_note: Optional[dict] = None


