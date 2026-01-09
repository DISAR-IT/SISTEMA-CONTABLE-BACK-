from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.sales_note import SalesNoteStatus


class SalesNoteItemBase(BaseModel):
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


class SalesNoteItemCreate(SalesNoteItemBase):
    pass


class SalesNoteItemUpdate(BaseModel):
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


class SalesNoteItemResponse(SalesNoteItemBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class SalesNoteBase(BaseModel):
    client_id: int = Field(..., description="ID del cliente")
    seller_id: Optional[int] = Field(None, description="ID del vendedor (opcional)")
    category_id: Optional[int] = Field(None, description="ID de categoría (opcional)")
    credit_type_id: Optional[int] = Field(None, description="ID de tipo de crédito (opcional)")
    establishment_id: int = Field(..., description="ID del punto de emisión")
    sales_note_number: str = Field(...)
    issue_date: date = Field(..., description="Fecha de emisión")
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = Field(None, description="ID de la forma de pago (catálogo)")
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[SalesNoteStatus] = SalesNoteStatus.DRAFT
    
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
    total_amount: Decimal = Field(0, ge=0, description="Total de la nota de venta")
    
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

    @validator('seller_id', 'category_id', 'credit_type_id', 'payment_form_id', pre=True)
    def validate_optional_fks(cls, v):
        """Convertir 0 a None para claves foráneas opcionales"""
        if v == 0 or v == '0':
            return None
        return v


class SalesNoteCreate(SalesNoteBase):
    # El número de nota de venta ya no es requerido al crear; se genera en backend
    sales_note_number: Optional[str] = None
    # El establecimiento se toma del contexto (header); no exigir en body
    establishment_id: Optional[int] = None
    # due_date no es requerido; se genera automáticamente desde issue_date
    due_date: Optional[date] = None
    items: List[SalesNoteItemCreate] = Field(..., min_items=1, description="Items de la nota de venta")


class SalesNoteUpdate(BaseModel):
    client_id: Optional[int] = None
    seller_id: Optional[int] = None
    category_id: Optional[int] = None
    credit_type_id: Optional[int] = None
    establishment_id: Optional[int] = None
    sales_note_number: Optional[str] = None
    issue_date: Optional[date] = None
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = None
    status: Optional[SalesNoteStatus] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    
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
    
    @validator('seller_id', 'category_id', 'credit_type_id', 'payment_form_id', pre=True)
    def validate_optional_fks(cls, v):
        """Convertir 0 a None para claves foráneas opcionales"""
        if v == 0 or v == '0':
            return None
        return v
    
    # Totales
    discount_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de descuento")
    total_amount: Optional[Decimal] = Field(None, ge=0, description="Total de la nota de venta")
    items: Optional[List[SalesNoteItemCreate]] = None


class SalesNoteResponse(SalesNoteBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    status: SalesNoteStatus
    client_name: Optional[str] = None
    seller_name: Optional[str] = None
    items: List[SalesNoteItemResponse] = []
    
    # Información del cliente
    client: Optional[dict] = None
    # Información del vendedor
    seller: Optional[dict] = None
    # Información de catálogos asociados
    payment_form: Optional[dict] = None
    category: Optional[dict] = None
    credit_type: Optional[dict] = None
    
    # Información del usuario que creó la nota de venta
    created_by_user: Optional[dict] = None
    
    @property
    def is_paid(self) -> bool:
        return self.status == SalesNoteStatus.PAID
    
    @property
    def is_cancelled(self) -> bool:
        return self.status == SalesNoteStatus.CANCELLED
    
    @property
    def is_overdue(self) -> bool:
        from datetime import date
        return self.status not in [SalesNoteStatus.PAID, SalesNoteStatus.CANCELLED] and self.due_date < date.today()
    
    class Config:
        from_attributes = True


class SalesNoteSearch(BaseModel):
    search: Optional[str] = None
    client_id: Optional[int] = None
    status: Optional[SalesNoteStatus] = None
    issue_date_from: Optional[date] = None
    issue_date_to: Optional[date] = None
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None
    is_paid: Optional[bool] = None
    is_overdue: Optional[bool] = None


class SalesNoteStatusUpdate(BaseModel):
    status: SalesNoteStatus = Field(..., description="Nuevo estado de la nota de venta")
    payment_date: Optional[date] = None
    notes: Optional[str] = None


class SalesNoteItemUpdateRequest(BaseModel):
    """Esquema para actualizar un item específico de nota de venta"""
    item_id: int = Field(..., description="ID del item a actualizar")
    item_data: SalesNoteItemUpdate = Field(..., description="Datos del item actualizado")
