from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class BankBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    type: str = Field(..., min_length=1, max_length=20)
    type_gestion: Optional[str] = Field(None, min_length=1, max_length=50)
    operation: Optional[str] = Field(None, min_length=1, max_length=50)
    is_active: bool = True


class BankCreate(BankBase):
    # id accepted optionally to allow UUID generation client-side; if not provided, API will generate
    id: Optional[str] = Field(None, max_length=36)


class BankUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    type: Optional[str] = Field(None, min_length=1, max_length=20)
    type_gestion: Optional[str] = Field(None, min_length=1, max_length=50)
    operation: Optional[str] = Field(None, min_length=1, max_length=50)
    is_active: Optional[bool] = None


class BankResponse(BankBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


