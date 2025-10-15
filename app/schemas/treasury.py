from pydantic import BaseModel, Field, condecimal
from typing import Optional
from datetime import date, datetime


class BankAccountBase(BaseModel):
    bank_name: str
    account_number: str
    type: str = Field(..., pattern="^(checking|savings)$")
    balance: condecimal(max_digits=14, decimal_places=2) = 0


class BankAccountCreate(BankAccountBase):
    pass


class BankAccountUpdate(BaseModel):
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    type: Optional[str] = Field(None, pattern="^(checking|savings)$")
    balance: Optional[condecimal(max_digits=14, decimal_places=2)] = None


class BankAccountResponse(BankAccountBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CashMovementBase(BaseModel):
    bank_account_id: Optional[int] = None
    type: str = Field(..., pattern="^(income|expense)$")
    reference: Optional[str] = None
    description: Optional[str] = None
    amount: condecimal(max_digits=14, decimal_places=2)
    date: date


class CashMovementCreate(CashMovementBase):
    pass


class CashMovementResponse(CashMovementBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


