from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class PaymentFormBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    apply_sell: bool = True
    apply_get: bool = True
    is_active: bool = True


class PaymentFormCreate(PaymentFormBase):
    pass


class PaymentFormUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=30)
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    apply_sell: Optional[bool] = None
    apply_get: Optional[bool] = None
    is_active: Optional[bool] = None


class PaymentFormResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    payment_form_sri_name: Optional[str] = None
    apply_sell: bool
    apply_get: bool
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PaymentFormSearch(BaseModel):
    search: Optional[str] = None
    is_active: Optional[bool] = None


