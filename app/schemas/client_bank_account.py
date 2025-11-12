from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime

from app.models.bank import AccountType, ClientBankAccountStatus


class ClientBankAccountBase(BaseModel):
    client_id: int
    bank_id: str = Field(..., max_length=36)
    bank_interbank_id: Optional[str] = Field(None, max_length=36)
    account_type: AccountType
    account_number: str = Field(..., min_length=1, max_length=30)
    is_interbank: bool = False
    registration_date: date
    status: Optional[ClientBankAccountStatus] = ClientBankAccountStatus.active


class ClientBankAccountCreate(ClientBankAccountBase):
    id: Optional[str] = Field(None, max_length=36)


class ClientBankAccountUpdate(BaseModel):
    account_type: Optional[AccountType] = None
    account_number: Optional[str] = Field(None, min_length=1, max_length=30)
    is_interbank: Optional[bool] = None
    registration_date: Optional[date] = None
    status: Optional[ClientBankAccountStatus] = None


class ClientBankAccountResponse(ClientBankAccountBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


