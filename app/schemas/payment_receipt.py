from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


# Schemas para PaymentReceiptItem
class PaymentReceiptItemBase(BaseModel):
    accounts_receivable_id: int
    amount: Decimal = Field(..., gt=0, description="Monto aplicado a la CxC")


class PaymentReceiptItemCreate(PaymentReceiptItemBase):
    pass


class PaymentReceiptItemResponse(PaymentReceiptItemBase, IDMixin, TimestampMixin, BaseSchema):
    receipt_id: int
    receivable: Optional[dict] = None


# Schemas para PaymentReceiptMethod
class PaymentReceiptMethodBase(BaseModel):
    amount: Decimal = Field(..., gt=0, description="Monto de la forma de pago")
    payment_form_id: Optional[int] = None
    bank_account_id: Optional[int] = Field(None, alias="client_bank_account_id")

    class Config:
        populate_by_name = True


class PaymentReceiptMethodCreate(PaymentReceiptMethodBase):
    pass


class PaymentReceiptMethodResponse(PaymentReceiptMethodBase, IDMixin, TimestampMixin, BaseSchema):
    receipt_id: int
    payment_form: Optional[dict] = None
    bank_account: Optional[dict] = None


# Schemas para PaymentReceipt
class PaymentReceiptBase(BaseModel):
    client_id: int
    date: date
    description: Optional[str] = None
    total_amount: Decimal = Field(..., gt=0, description="Monto total del recibo")


class PaymentReceiptCreate(BaseModel):
    client_id: int
    date: date
    description: Optional[str] = None
    total_amount: Optional[Decimal] = Field(None, gt=0, description="Monto total del recibo (se calcula automáticamente si no se proporciona)")
    items: List[PaymentReceiptItemCreate] = Field(..., min_items=1, description="Facturas/CxC a pagar")
    methods: List[PaymentReceiptMethodCreate] = Field(..., min_items=1, description="Formas de pago")


class PaymentReceiptUpdate(BaseModel):
    description: Optional[str] = None
    methods: Optional[List[PaymentReceiptMethodCreate]] = Field(None, description="Nuevas formas de pago (reemplazan las anteriores)")


class PaymentReceiptResponse(PaymentReceiptBase, IDMixin, TimestampMixin, BaseSchema):
    receipt_number: str = Field(..., description="Número del recibo (ID con ceros)")
    company_id: int
    items: List[PaymentReceiptItemResponse] = []
    methods: List[PaymentReceiptMethodResponse] = []
    client: Optional[dict] = None


class PaymentReceiptListResponse(BaseModel):
    """Schema para el listado de recibos de pago con estructura completa"""
    numero: int = Field(..., description="Número del recibo (ID)")
    cliente: str = Field(..., description="Nombre del cliente")
    identificacion: str = Field(..., description="Identificación del cliente")
    fecha: date = Field(..., description="Fecha del recibo")
    estado: str = Field(default="Procesado", description="Estado del recibo")
    ventas: str = Field(..., description="Facturas y notas de venta cobradas")
    cobros: str = Field(..., description="Descripción y métodos de cobro")
    cobro_amount: Decimal = Field(..., description="Monto cobrado", alias="$ Cobro")
    retenciones_amount: Decimal = Field(default=Decimal("0.00"), description="Monto de retenciones", alias="$ Retenciones")
    total_amount: Decimal = Field(..., description="Monto total", alias="$ Total")
    usuario_procesa: Optional[str] = Field(default=None, description="Usuario que procesó el recibo")

    class Config:
        from_attributes = True
        populate_by_name = True

