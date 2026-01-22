from pydantic import BaseModel, Field, validator
from typing import Optional, List, Union
from datetime import datetime, date
from decimal import Decimal
from app.models.invoice import InvoiceStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.schemas.accounting import JournalEntryResponse


class InvoiceItemBase(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    warehouse_id: Optional[int] = Field(None, description="ID de la bodega desde donde sale el producto")
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)
    
    # Totales calculados desde el frontend
    subtotal: Decimal = Field(0, ge=0, description="Subtotal del item")
    iva_amount: Decimal = Field(0, ge=0, description="Monto de IVA del item")
    ice_amount: Decimal = Field(0, ge=0, description="Monto de ICE del item")
    irbpnr_amount: Decimal = Field(0, ge=0, description="Monto de IRBPNR del item")
    total_amount: Decimal = Field(0, ge=0, description="Total del item")
    
    @validator('warehouse_id', 'product_id', 'service_id', pre=True)
    def validate_optional_ids(cls, v):
        if v == 0 or v == '0':
            return None
        return v


class InvoiceItemCreate(InvoiceItemBase):
    pass


class InvoiceItemUpdate(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    warehouse_id: Optional[int] = Field(None, description="ID de la bodega desde donde sale el producto")
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    quantity: Optional[Decimal] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, ge=0)
    discount_percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    
    # Totales calculados desde el frontend
    subtotal: Optional[Decimal] = Field(None, ge=0, description="Subtotal del item")
    iva_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de IVA del item")
    ice_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de ICE del item")
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de IRBPNR del item")
    total_amount: Optional[Decimal] = Field(None, ge=0, description="Total del item")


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
    seller_id: Optional[int] = Field(None, description="ID del vendedor (opcional)")
    category_id: Optional[int] = Field(None, description="ID de categoría (opcional)")
    credit_type_id: Optional[int] = Field(None, description="ID de tipo de crédito (opcional)")
    establishment_id: int = Field(..., description="ID del punto de emisión")
    invoice_number: str = Field(..., min_length=1, max_length=20)
    issue_date: date = Field(..., description="Fecha de emisión")
    due_date: date = Field(..., description="Fecha de vencimiento")
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = Field(None, description="ID de la forma de pago (catálogo)")
    client_bank_account_id: Optional[str] = Field(None, max_length=36, description="ID de la cuenta de banco del cliente")
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[InvoiceStatus] = InvoiceStatus.DRAFT
    no_authorization: Optional[str] = Field(None, max_length=60, description="Número de autorización opcional")
    journal_id: Optional[int] = Field(None, description="ID del asiento contable (opcional)")
    credit_number: Optional[int] = Field(None, description="Número de créditos")
    
    # Subtotales por tipo de impuesto
    subtotal_15: Decimal = Field(0, ge=0, description="Subtotal con IVA 15%")
    subtotal_5: Decimal = Field(0, ge=0, description="Subtotal con IVA 5%")
    subtotal_0: Decimal = Field(0, ge=0, description="Subtotal con IVA 0%")
    subtotal_objeto: Decimal = Field(0, ge=0, description="Subtotal objeto de IVA")
    subtotal_exento: Decimal = Field(0, ge=0, description="Subtotal exento de IVA")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Field(0, ge=0, description="Monto de IVA 15%")
    iva_amount_5: Decimal = Field(0, ge=0, description="Monto de IVA 5%")
    ice_amount: str = Field("0", description="Monto de ICE")
    irbpnr_amount: Decimal = Field(0, ge=0, description="Monto de IRBPNR")
    
    # Totales
    discount_amount: Decimal = Field(0, ge=0, description="Monto de descuento")
    total_amount: Decimal = Field(0, ge=0, description="Total de la factura")
    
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
        """Convertir ice_amount a string si es necesario"""
        if v is None:
            return "0"
        return str(v)


class InvoiceCreate(InvoiceBase):
    # El número de factura ya no es requerido al crear; se genera en backend
    invoice_number: Optional[str] = None
    # El establecimiento se toma del contexto (header); no exigir en body
    establishment_id: Optional[int] = None
    items: List[InvoiceItemCreate] = Field(..., min_items=1, description="Items de la factura")


class InvoiceUpdate(BaseModel):
    client_id: Optional[int] = None
    seller_id: Optional[int] = None
    category_id: Optional[int] = None
    credit_type_id: Optional[int] = None
    establishment_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = None
    client_bank_account_id: Optional[str] = Field(None, max_length=36)
    status: Optional[InvoiceStatus] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    no_authorization: Optional[str] = Field(None, max_length=60)
    credit_number: Optional[int] = None
    
    @validator('ice_amount', pre=True)
    def validate_ice_amount(cls, v):
        """Convertir ice_amount a string si es necesario"""
        if v is None:
            return None
        return str(v)
    
    # Subtotales por tipo de impuesto
    subtotal_15: Optional[Decimal] = Field(None, ge=0, description="Subtotal con IVA 15%")
    subtotal_5: Optional[Decimal] = Field(None, ge=0, description="Subtotal con IVA 5%")
    subtotal_0: Optional[Decimal] = Field(None, ge=0, description="Subtotal con IVA 0%")
    subtotal_objeto: Optional[Decimal] = Field(None, ge=0, description="Subtotal objeto de IVA")
    subtotal_exento: Optional[Decimal] = Field(None, ge=0, description="Subtotal exento de IVA")
    
    # Montos de impuestos
    iva_amount_15: Optional[Decimal] = Field(None, ge=0, description="Monto de IVA 15%")
    iva_amount_5: Optional[Decimal] = Field(None, ge=0, description="Monto de IVA 5%")
    ice_amount: Optional[str] = Field(None, description="Monto de ICE")
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de IRBPNR")
    
    # Totales
    discount_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de descuento")
    total_amount: Optional[Decimal] = Field(None, ge=0, description="Total de la factura")


from app.schemas.client import ClientResponse
from app.schemas.client_bank_account import ClientBankAccountResponse

class InvoiceResponse(InvoiceBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    status: InvoiceStatus
    access_code: Optional[str] = None
    reason_error: Optional[str] = None
    client_name: Optional[str] = None
    seller_name: Optional[str] = None
    items: List[InvoiceItemResponse] = []
    
    # Información del cliente
    client: Optional[ClientResponse] = None
    # Información del vendedor
    seller: Optional[dict] = None
    # Información de catálogos asociados
    payment_form: Optional[dict] = None
    category: Optional[dict] = None
    credit_type: Optional[dict] = None
    client_bank_account: Optional[ClientBankAccountResponse] = None
    
    # Contabilidad
    journal_id: Optional[int] = Field(None, description="ID del asiento contable")

    # Información del usuario que creó la factura
    created_by_user: Optional[dict] = None
    # Información contable
    journal_entry: Optional[JournalEntryResponse] = None
    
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
    notes: Optional[str] = None
    ambient: Optional[int] = Field(None, description="Ambiente para firma electrónica (1: Pruebas, 2: Producción)")


class InvoiceAuthorizationUpdate(BaseModel):
    """Esquema para actualizar el campo no_authorization de la factura"""
    no_authorization: Optional[str] = Field(None, max_length=60)


class InvoiceItemUpdateRequest(BaseModel):
    """Esquema para actualizar un item específico de factura"""
    item_id: int = Field(..., description="ID del item a actualizar")
    item_data: InvoiceItemUpdate = Field(..., description="Datos del item actualizado")
