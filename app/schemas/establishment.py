from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class EstablishmentBase(BaseModel):
    point_emission: str = Field(..., min_length=1, max_length=20)
    code: str = Field(..., min_length=1, max_length=20)
    address: str = Field(..., min_length=5, max_length=255)
    # Secuenciales iniciales
    invoice_seq: int = Field(0, ge=0)
    credit_note_seq: int = Field(0, ge=0)
    debit_note_seq: int = Field(0, ge=0)
    retention_seq: int = Field(0, ge=0)
    purchase_liq_seq: int = Field(0, ge=0)
    shipping_guide_seq: int = Field(0, ge=0)
    # Información para identificar el punto de emisión
    info: Optional[str] = Field(None, max_length=2000)


class EstablishmentCreate(EstablishmentBase):
    pass


class EstablishmentUpdate(BaseModel):
    point_emission: Optional[str] = Field(None, min_length=1, max_length=20)
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    address: Optional[str] = Field(None, min_length=5, max_length=255)
    invoice_seq: Optional[int] = Field(None, ge=0)
    credit_note_seq: Optional[int] = Field(None, ge=0)
    debit_note_seq: Optional[int] = Field(None, ge=0)
    retention_seq: Optional[int] = Field(None, ge=0)
    purchase_liq_seq: Optional[int] = Field(None, ge=0)
    shipping_guide_seq: Optional[int] = Field(None, ge=0)
    info: Optional[str] = Field(None, max_length=2000)


class EstablishmentResponse(EstablishmentBase):
    id: int
    company_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
