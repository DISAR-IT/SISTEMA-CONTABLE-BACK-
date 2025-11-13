from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.receivables import AccountsReceivableStatus
from app.models.common import PaymentMethod


class AccountReceivableBase(BaseModel):
    client_id: int
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    date_issue: date
    date_due: date
    total_amount: Decimal = Field(..., ge=0)
    balance: Decimal = Field(..., ge=0)
    status: Optional[AccountsReceivableStatus] = AccountsReceivableStatus.PENDING
    currency: Optional[str] = Field("USD", min_length=3, max_length=3)


class AccountReceivableCreate(AccountReceivableBase):
    pass


class AccountReceivableUpdate(BaseModel):
    date_due: Optional[date] = None
    status: Optional[AccountsReceivableStatus] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=3)


class AccountReceivableResponse(AccountReceivableBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    journal_id: Optional[int] = None
    # Campos enriquecidos opcionales
    client: Optional[dict] = None
    invoice: Optional[dict] = None
    sales_note: Optional[dict] = None
    journal: Optional[dict] = None


class ReceivableInstallmentPatch(BaseModel):
    id: int = Field(..., description="ID de la cuota (CxC)")
    date_due: date
    amount: Decimal = Field(..., gt=0)


class ReceivableScheduleUpdate(BaseModel):
    installments: List[ReceivableInstallmentPatch] = Field(..., min_items=1)


class AccountReceivablePaymentBase(BaseModel):
    accounts_receivable_id: int
    date: date
    amount: Decimal = Field(..., gt=0)
    payment_method: Optional[PaymentMethod] = None
    bank_account_id: Optional[int] = None
    # Overrides contables opcionales:
    # Para CxC: Dr = banco/caja (debit_account_id), Cr = clientes (credit_account_id)
    debit_account_id: Optional[int] = Field(None, description="Cuenta contable (debe)")
    credit_account_id: Optional[int] = Field(None, description="Cuenta contable (haber)")


class AccountReceivablePaymentCreate(AccountReceivablePaymentBase):
    pass


class AccountReceivablePaymentResponse(AccountReceivablePaymentBase, IDMixin, BaseSchema):
    company_id: int
    cash_movement_id: Optional[int] = None
    journal_id: Optional[int] = None


