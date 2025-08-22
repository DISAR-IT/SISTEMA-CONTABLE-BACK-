from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class CompanyConfigBase(BaseModel):
    obligated_contabily: bool = Field(False, description="Si está obligado a llevar contabilidad")
    itax_especial: Optional[str] = Field(None, max_length=100)
    secuencial: Optional[str] = Field(None, max_length=50)
    signature_path: Optional[str] = Field(None, max_length=255)


class CompanyConfigCreate(CompanyConfigBase):
    pass


class CompanyConfigUpdate(BaseModel):
    obligated_contabily: Optional[bool] = None
    itax_especial: Optional[str] = Field(None, max_length=100)
    secuencial: Optional[str] = Field(None, max_length=50)
    signature_path: Optional[str] = Field(None, max_length=255)


class CompanyConfigResponse(CompanyConfigBase):
    id: int
    company_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
