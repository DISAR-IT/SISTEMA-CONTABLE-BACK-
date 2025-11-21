from typing import List, Optional
from datetime import date, datetime
from pydantic import BaseModel, Field, condecimal, validator

from app.schemas.common import BaseSchema, IDMixin, TimestampMixin


class AccountBase(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=255)
    type: str = Field(..., pattern="^(ASSET|LIABILITY|EQUITY|INCOME|EXPENSE)$")
    code_sri: Optional[str] = Field(None, max_length=50)
    parent_id: Optional[int] = None
    is_active: bool = True


class AccountCreate(AccountBase):
    pass


class AccountUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=50)
    name: Optional[str] = Field(None, max_length=255)
    type: Optional[str] = Field(None, pattern="^(ASSET|LIABILITY|EQUITY|INCOME|EXPENSE)$")
    code_sri: Optional[str] = Field(None, max_length=50)
    parent_id: Optional[int] = None
    is_active: Optional[bool] = None


class AccountResponse(AccountBase, IDMixin, TimestampMixin):
    children: List["AccountResponse"] = []


class JournalLineBase(BaseModel):
    account_id: int
    description: Optional[str] = None
    debit: condecimal(max_digits=14, decimal_places=2) = Field(0)
    credit: condecimal(max_digits=14, decimal_places=2) = Field(0)

    @validator("debit", "credit")
    def non_negative(cls, v):
        if v is None:
            return v
        if v < 0:
            raise ValueError("Los valores de débito/crédito no pueden ser negativos")
        return v


class JournalLineCreate(JournalLineBase):
    pass


class JournalLineResponse(JournalLineBase, IDMixin):
    pass


class JournalEntryBase(BaseModel):
    date: date
    description: Optional[str] = None
    reference_id: Optional[int] = None
    origin: str = Field("MANUAL", pattern="^(SALE|PURCHASE|RETENTION|PAYROLL|MANUAL)$")
    lines: List[JournalLineCreate]


class JournalEntryCreate(JournalEntryBase):
    pass


class JournalEntryUpdate(BaseModel):
    date: Optional[date] = None
    description: Optional[str] = None
    reference_id: Optional[int] = None
    origin: Optional[str] = Field(None, pattern="^(SALE|PURCHASE|RETENTION|PAYROLL|MANUAL)$")
    lines: Optional[List[JournalLineCreate]] = None


class JournalEntryResponse(JournalEntryBase, IDMixin, TimestampMixin):
    total_debit: condecimal(max_digits=14, decimal_places=2)
    total_credit: condecimal(max_digits=14, decimal_places=2)


class TaxBase(BaseModel):
    code: str
    name: str
    percentage: condecimal(max_digits=5, decimal_places=2)
    type: str = Field(..., pattern="^(IVA|ICE|IR)$")
    is_active: bool = True


class TaxCreate(TaxBase):
    pass


class TaxUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    type: Optional[str] = Field(None, pattern="^(IVA|ICE|IR)$")
    is_active: Optional[bool] = None


class TaxResponse(TaxBase, IDMixin, TimestampMixin):
    pass


class RetentionBase(BaseModel):
    type: str = Field(..., pattern="^(IVA|RENTA)$")
    base_amount: condecimal(max_digits=14, decimal_places=2)
    percentage: condecimal(max_digits=5, decimal_places=2)
    retained_amount: condecimal(max_digits=14, decimal_places=2)
    authorization_number: Optional[str] = None
    date: date
    journal_id: Optional[int] = None


class RetentionCreate(RetentionBase):
    pass


class RetentionUpdate(BaseModel):
    type: Optional[str] = Field(None, pattern="^(IVA|RENTA)$")
    base_amount: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    retained_amount: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    authorization_number: Optional[str] = None
    date: Optional[date] = None
    journal_id: Optional[int] = None


class RetentionResponse(RetentionBase, IDMixin, TimestampMixin):
    pass


class ValidateEntryRequest(BaseModel):
    lines: List[JournalLineCreate]


class TrialBalanceRow(BaseModel):
    account_id: int
    account_code: str
    account_name: str
    debit: condecimal(max_digits=14, decimal_places=2)
    credit: condecimal(max_digits=14, decimal_places=2)


class TrialBalanceResponse(BaseModel):
    rows: List[TrialBalanceRow]
    total_debit: condecimal(max_digits=14, decimal_places=2)
    total_credit: condecimal(max_digits=14, decimal_places=2)


AccountResponse.model_rebuild()

