from pydantic import BaseModel, Field, condecimal, model_validator
from typing import Optional, Any
from datetime import date, datetime


class BankAccountBase(BaseModel):
    bank_name: str
    account_number: str
    type: str = Field(..., pattern="^(checking|savings)$")
    balance: condecimal(max_digits=14, decimal_places=2) = 0
    account_id: Optional[int] = None


class BankAccountCreate(BankAccountBase):
    pass


class BankAccountUpdate(BaseModel):
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    type: Optional[str] = Field(None, pattern="^(checking|savings)$")
    balance: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    account_id: Optional[int] = None


class BankAccountResponse(BankAccountBase):
    id: int
    account_code: Optional[str] = None
    account_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @model_validator(mode="before")
    @classmethod
    def flatten_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return cls.ORMProxy(data)
        return data

    class ORMProxy:
        def __init__(self, obj):
            self._obj = obj

        def __getattr__(self, name):
            if name == "account_code":
                return (
                    self._obj.account.code
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )
            if name == "account_name":
                return (
                    self._obj.account.name
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )
            return getattr(self._obj, name)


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
