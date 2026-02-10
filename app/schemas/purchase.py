from pydantic import BaseModel, Field, validator
from typing import Optional, List, Union
from datetime import datetime, date
from decimal import Decimal
from app.models.purchase import PurchaseStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.schemas.accounting import JournalEntryResponse


class PurchaseItemBase(BaseModel):
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    warehouse_id: Optional[int] = Field(None, description="ID de la bodega hacia donde entra el producto")
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(0, ge=0, le=100)
    is_transit: bool = Field(False, description="Indica si el item está en tránsito")
    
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


class PurchaseItemCreate(PurchaseItemBase):
    pass


class PurchaseItemUpdate(BaseModel):
    id: Optional[int] = None
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    warehouse_id: Optional[int] = Field(None, description="ID de la bodega hacia donde entra el producto")
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    quantity: Optional[Decimal] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, ge=0)
    discount_percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    is_transit: Optional[bool] = Field(None, description="Indica si el item está en tránsito")
    
    # Totales calculados desde el frontend
    subtotal: Optional[Decimal] = Field(None, ge=0, description="Subtotal del item")
    iva_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de IVA del item")
    ice_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de ICE del item")
    irbpnr_amount: Optional[Decimal] = Field(None, ge=0, description="Monto de IRBPNR del item")
    total_amount: Optional[Decimal] = Field(None, ge=0, description="Total del item")
    
    @validator('warehouse_id', 'product_id', 'service_id', pre=True)
    def validate_optional_ids(cls, v):
        if v == 0 or v == '0':
            return None
        return v


class PurchaseItemResponse(PurchaseItemBase, IDMixin, TimestampMixin, BaseSchema):
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    product: Optional[dict] = None
    service: Optional[dict] = None
    warehouse: Optional[dict] = None
    
    class Config:
        from_attributes = True


class PurchaseBase(BaseModel):
    supplier_id: int = Field(..., description="ID del proveedor")
    category_id: Optional[int] = Field(None, description="ID de categoría (opcional)")
    credit_type_id: Optional[int] = Field(None, description="ID de tipo de crédito (opcional)")
    invoice_number: str = Field(..., min_length=1, max_length=20, description="Número de factura del proveedor")
    authorization_number: Optional[str] = Field(None, max_length=64, description="Número de autorización del documento")
    
    issue_date: date = Field(..., description="Fecha de emisión")
    due_date: date = Field(..., description="Fecha de vencimiento")
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = Field(None, description="ID de la forma de pago (catálogo)")
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    status: Optional[PurchaseStatus] = PurchaseStatus.DRAFT
    journal_id: Optional[int] = Field(None, description="ID del asiento contable (opcional)")
    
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
    
    @validator('supplier_id', 'category_id', 'credit_type_id', 'payment_form_id', 'journal_id', pre=True)
    def validate_optional_ids(cls, v):
        if v == 0 or v == '0':
            return None
        return v


class PurchaseCreate(PurchaseBase):
    # En compras, el número de factura ES requerido al crear (lo da el proveedor)
    invoice_number: str = Field(..., min_length=1, max_length=20)
    items: List[PurchaseItemCreate] = Field(..., min_items=1, description="Items de la compra")


class PurchaseUpdate(BaseModel):
    supplier_id: Optional[int] = None
    category_id: Optional[int] = None
    credit_type_id: Optional[int] = None
    invoice_number: Optional[str] = Field(None, min_length=1, max_length=20)
    authorization_number: Optional[str] = Field(None, max_length=64)
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_date: Optional[date] = None
    payment_form_id: Optional[int] = None
    journal_id: Optional[int] = Field(None, description="ID del asiento contable")
    status: Optional[PurchaseStatus] = None
    notes: Optional[str] = None
    terms_conditions: Optional[str] = None
    
    @validator('supplier_id', 'category_id', 'credit_type_id', 'payment_form_id', 'journal_id', pre=True)
    def validate_optional_ids(cls, v):
        if v == 0 or v == '0':
            return None
        return v
    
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
    
    items: Optional[List[PurchaseItemUpdate]] = None


class PurchaseResponse(PurchaseBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    created_by_user_id: int
    status: PurchaseStatus
    
    items: List[PurchaseItemResponse] = []
    
    # Información del proveedor
    supplier: Optional[dict] = None
    # Información de catálogos asociados
    payment_form: Optional[dict] = None
    category: Optional[dict] = None
    credit_type: Optional[dict] = None
    
    # Contabilidad
    journal_id: Optional[int] = Field(None, description="ID del asiento contable")

    # Información del usuario que creó la factura
    created_by_user: Optional[dict] = None
    # Información contable
    journal_entry: Optional[JournalEntryResponse] = None
    
    @property
    def is_paid(self) -> bool:
        # Placeholder logic
        return False
    
    @property
    def is_completed(self) -> bool:
        return self.status == PurchaseStatus.COMPLETED
    
    class Config:
        from_attributes = True


class PurchaseSearch(BaseModel):
    search: Optional[str] = None
    supplier_id: Optional[int] = None
    status: Optional[PurchaseStatus] = None
    is_transit: Optional[bool] = None
    issue_date_from: Optional[date] = None
    issue_date_to: Optional[date] = None
    due_date_from: Optional[date] = None
    due_date_to: Optional[date] = None


class PurchaseStatusUpdate(BaseModel):
    status: PurchaseStatus = Field(..., description="Nuevo estado de la compra")
    payment_date: Optional[date] = None
    notes: Optional[str] = None
