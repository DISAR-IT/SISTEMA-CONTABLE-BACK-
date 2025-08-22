from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class EstablishmentBase(BaseModel):
    point_emission: str = Field(..., min_length=1, max_length=20)
    code: str = Field(..., min_length=1, max_length=20)
    address: str = Field(..., min_length=5, max_length=255)


class EstablishmentCreate(EstablishmentBase):
    pass


class EstablishmentUpdate(BaseModel):
    point_emission: Optional[str] = Field(None, min_length=1, max_length=20)
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    address: Optional[str] = Field(None, min_length=5, max_length=255)


class EstablishmentResponse(EstablishmentBase):
    id: int
    company_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
