from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import date
from decimal import Decimal
from app.models.invoice import InvoiceStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class DocumentInfo(BaseModel):
    """Información del documento origen (compra)"""
    id: int = Field(..., description="ID del documento (compra)")
    type: str = Field(..., description="Tipo de documento: 'purchase'")
    
    @validator('type')
    def validate_document_type(cls, v):
        value = (v or '').strip().lower()
        if value != "purchase":
            raise ValueError("document.type debe ser 'purchase'")
        return value


class SupplierCreditNoteItemBase(BaseModel):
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


class SupplierCreditNoteItemCreate(SupplierCreditNoteItemBase):
    pass


class SupplierCreditNoteItemResponse(SupplierCreditNoteItemBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal

    class Config:
        from_attributes = True


class SupplierCreditNoteBase(BaseModel):
    document: DocumentInfo = Field(..., description="Documento origen (compra)")
    tipo_nc: str = Field(..., description="Tipo de nota de crédito: 'valorada', etc.")
    issue_date: date = Field(...)
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[InvoiceStatus] = InvoiceStatus.DRAFT
    no_authorization: Optional[str] = Field(None, max_length=60)
    reason: Optional[str] = Field(None, description="Motivo de la nota de crédito")
    payment_method: Optional[str] = Field(None, description="Método de pago")
    
    supplier_credit_note_number: Optional[str] = Field(None, description="Número de la nota de crédito del proveedor")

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


class SupplierCreditNoteCreate(SupplierCreditNoteBase):
    due_date: Optional[date] = None
    items: List[SupplierCreditNoteItemCreate] = Field(..., min_items=1)
    environment: Optional[str] = Field("1", description="Ambiente SRI: 1 para pruebas, 2 para producción")


class SupplierCreditNoteUpdate(BaseModel):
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
    
    supplier_credit_note_number: Optional[str] = None


class SupplierCreditNoteStatusUpdate(BaseModel):
    status: InvoiceStatus = Field(...)
    notes: Optional[str] = None


class SupplierCreditNoteResponse(IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    credit_note_number: str
    purchase_id: Optional[int] = None
    document_type: str
    tipo_nc: str
    supplier_name: Optional[str] = None
    point_emission_id: Optional[int] = None
    status: InvoiceStatus
    access_code: Optional[str] = None
    sri_message: Optional[str] = None
    xml_content: Optional[str] = None
    no_authorization: Optional[str] = None
    authorization_number: Optional[str] = None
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
    
    document_info: Optional[dict] = None
    liquidado: Optional[Decimal] = Field(None, description="Valor total liquidado")
    por_liquidar: Optional[Decimal] = Field(None, description="Saldo por liquidar")
    authorization_date: Optional[date] = Field(None, description="Fecha de autorización")
    
    items: List[SupplierCreditNoteItemResponse] = []
    
    supplier: Optional[dict] = None
    created_by_user: Optional[dict] = None
    purchase: Optional[dict] = None
