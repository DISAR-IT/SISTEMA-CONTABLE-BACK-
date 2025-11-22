from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class BankInterbankBase(BaseModel):
    bank_id: str = Field(..., max_length=36)
    name: str = Field(..., min_length=1, max_length=100)
    bce_code: str = Field(..., min_length=1, max_length=10)
    is_active: bool = True


class BankInterbankCreate(BankInterbankBase):
    id: Optional[str] = Field(None, max_length=36)


class BankInterbankUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    bce_code: Optional[str] = Field(None, min_length=1, max_length=10)
    is_active: Optional[bool] = None


class BankInterbankResponse(BankInterbankBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    bank_name: Optional[str] = None

    class Config:
        from_attributes = True


