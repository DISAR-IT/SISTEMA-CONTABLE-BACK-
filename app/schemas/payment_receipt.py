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
    client_bank_account_id: Optional[str] = None


class PaymentReceiptMethodCreate(PaymentReceiptMethodBase):
    pass


class PaymentReceiptMethodResponse(PaymentReceiptMethodBase, IDMixin, TimestampMixin, BaseSchema):
    receipt_id: int
    payment_form: Optional[dict] = None
    client_bank_account: Optional[dict] = None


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
    date: Optional[date] = None
    description: Optional[str] = None
    total_amount: Optional[Decimal] = Field(None, gt=0)


class PaymentReceiptResponse(PaymentReceiptBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    items: List[PaymentReceiptItemResponse] = []
    methods: List[PaymentReceiptMethodResponse] = []
    client: Optional[dict] = None


class PaymentReceiptListResponse(BaseModel):
    """Schema simplificado para el listado de recibos de pago"""
    id: int
    client_name: str = Field(..., description="Nombre del cliente")
    client_identification: str = Field(..., description="Identificación del cliente")
    registration_date: datetime = Field(..., description="Fecha en la que se registró el cobro")
    status: str = Field(default="activo", description="Estado del recibo")
    total_amount: Decimal = Field(..., description="Valor del cobro")

    class Config:
        from_attributes = True

