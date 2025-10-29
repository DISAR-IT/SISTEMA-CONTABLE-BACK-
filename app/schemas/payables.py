from pydantic import BaseModel, Field
from typing import Optional
from datetime import date
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.payables import AccountsPayableStatus
from app.models.invoice import PaymentMethod


class AccountPayableBase(BaseModel):
    supplier_id: int
    purchase_settlement_id: Optional[int] = None
    date_issue: date
    date_due: date
    total_amount: Decimal = Field(..., ge=0)
    balance: Decimal = Field(..., ge=0)
    status: Optional[AccountsPayableStatus] = AccountsPayableStatus.PENDING
    currency: Optional[str] = Field("USD", min_length=3, max_length=3)


class AccountPayableCreate(AccountPayableBase):
    pass


class AccountPayableUpdate(BaseModel):
    date_due: Optional[date] = None
    status: Optional[AccountsPayableStatus] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=3)


class AccountPayableResponse(AccountPayableBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    journal_id: Optional[int] = None


class AccountPayablePaymentBase(BaseModel):
    accounts_payable_id: int
    date: date
    amount: Decimal = Field(..., gt=0)
    payment_method: Optional[PaymentMethod] = None
    bank_account_id: Optional[int] = None
    # Overrides contables opcionales:
    # Para CxP: Dr = proveedores (debit_account_id), Cr = banco/caja (credit_account_id)
    debit_account_id: Optional[int] = Field(None, description="Cuenta contable (debe)")
    credit_account_id: Optional[int] = Field(None, description="Cuenta contable (haber)")


class AccountPayablePaymentCreate(AccountPayablePaymentBase):
    pass


class AccountPayablePaymentResponse(AccountPayablePaymentBase, IDMixin, BaseSchema):
    company_id: int
    cash_movement_id: Optional[int] = None
    journal_id: Optional[int] = None


