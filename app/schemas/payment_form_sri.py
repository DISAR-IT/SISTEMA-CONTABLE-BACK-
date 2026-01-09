from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class PaymentFormSRIBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=100)
    is_active: bool = True


class PaymentFormSRICreate(PaymentFormSRIBase):
    pass


class PaymentFormSRIUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=30)
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    is_active: Optional[bool] = None


class PaymentFormSRIResponse(BaseModel):
    id: int
    code: str
    name: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PaymentFormSRISearch(BaseModel):
    search: Optional[str] = None
    is_active: Optional[bool] = None


