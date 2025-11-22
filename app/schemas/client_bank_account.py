from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime

from app.models.bank import ClientBankAccountStatus


class ClientBankAccountBase(BaseModel):
    client_id: int
    bank_id: Optional[str] = Field(None, max_length=36)
    bank_interbank_id: Optional[str] = Field(None, max_length=36)
    account_type: str = Field(..., min_length=1, max_length=20, description="Tipo de cuenta (texto libre)")
    account_number: str = Field(..., min_length=1, max_length=30)
    is_interbank: bool = False
    registration_date: date
    status: Optional[ClientBankAccountStatus] = ClientBankAccountStatus.active
    observaciones: Optional[str] = Field(None, max_length=1000)


class ClientBankAccountCreate(ClientBankAccountBase):
    id: Optional[str] = Field(None, max_length=36)


class ClientBankAccountUpdate(BaseModel):
    bank_id: Optional[str] = Field(None, max_length=36)
    bank_interbank_id: Optional[str] = Field(None, max_length=36)
    account_type: Optional[str] = Field(None, min_length=1, max_length=20)
    account_number: Optional[str] = Field(None, min_length=1, max_length=30)
    is_interbank: Optional[bool] = None
    registration_date: Optional[date] = None
    status: Optional[ClientBankAccountStatus] = None
    observaciones: Optional[str] = Field(None, max_length=1000)


class ClientBankAccountResponse(ClientBankAccountBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


