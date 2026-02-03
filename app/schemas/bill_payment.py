from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


# Schemas para BillPaymentItem
class BillPaymentItemBase(BaseModel):
    accounts_payable_id: int
    amount: Decimal = Field(..., gt=0, description="Monto aplicado a la CxP")


class BillPaymentItemCreate(BillPaymentItemBase):
    pass


class BillPaymentItemResponse(BillPaymentItemBase, IDMixin, TimestampMixin, BaseSchema):
    bill_payment_id: int
    payable: Optional[dict] = None


# Schemas para BillPaymentMethod
class BillPaymentMethodBase(BaseModel):
    amount: Decimal = Field(..., gt=0, description="Monto de la forma de pago")
    payment_form_id: Optional[int] = None
    bank_account_id: Optional[int] = Field(None, alias="supplier_bank_account_id")

    class Config:
        populate_by_name = True


class BillPaymentMethodCreate(BillPaymentMethodBase):
    pass


class BillPaymentMethodResponse(BillPaymentMethodBase, IDMixin, TimestampMixin, BaseSchema):
    bill_payment_id: int
    payment_form: Optional[dict] = None
    bank_account: Optional[dict] = None


# Schemas para BillPayment
class BillPaymentBase(BaseModel):
    supplier_id: int
    date: date
    description: Optional[str] = None
    total_amount: Decimal = Field(..., gt=0, description="Monto total del pago")


class BillPaymentCreate(BaseModel):
    supplier_id: int
    date: date
    description: Optional[str] = None
    total_amount: Optional[Decimal] = Field(None, gt=0, description="Monto total del pago (se calcula automáticamente si no se proporciona)")
    items: List[BillPaymentItemCreate] = Field(..., min_items=1, description="Facturas/CxP a pagar")
    methods: List[BillPaymentMethodCreate] = Field(..., min_items=1, description="Formas de pago")


class BillPaymentUpdate(BaseModel):
    description: Optional[str] = None
    methods: Optional[List[BillPaymentMethodCreate]] = Field(None, description="Nuevas formas de pago (reemplazan las anteriores)")


class BillPaymentResponse(BillPaymentBase, IDMixin, TimestampMixin, BaseSchema):
    payment_number: str = Field(..., description="Número del pago (ID con ceros)")
    company_id: int
    items: List[BillPaymentItemResponse] = []
    methods: List[BillPaymentMethodResponse] = []
    supplier: Optional[dict] = None


class BillPaymentListResponse(BaseModel):
    """Schema para el listado de pagos a proveedores con estructura completa"""
    numero: int = Field(..., description="Número del pago (ID)")
    proveedor: str = Field(..., description="Nombre del proveedor")
    identificacion: str = Field(..., description="Identificación del proveedor")
    fecha: date = Field(..., description="Fecha del pago")
    estado: str = Field(default="Procesado", description="Estado del pago")
    compras: str = Field(..., description="Facturas de compra pagadas")
    pagos: str = Field(..., description="Descripción y métodos de pago")
    pago_amount: Decimal = Field(..., description="Monto pagado", alias="$ Pago")
    retenciones_amount: Decimal = Field(default=Decimal("0.00"), description="Monto de retenciones", alias="$ Retenciones")
    total_amount: Decimal = Field(..., description="Monto total", alias="$ Total")
    usuario_procesa: Optional[str] = Field(default=None, description="Usuario que procesó el pago")

    class Config:
        from_attributes = True
        populate_by_name = True
