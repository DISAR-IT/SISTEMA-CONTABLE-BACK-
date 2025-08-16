from pydantic import BaseModel, Field, validator
from typing import Optional
from decimal import Decimal
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class CompanyConfigBase(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=255)
    ruc: str = Field(..., min_length=13, max_length=13)
    address: str = Field(..., min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = None
    website: Optional[str] = None
    
    # Configuración de impuestos
    iva_rate: Decimal = Field(12.00, ge=0, le=100)
    ice_rate: Decimal = Field(0.00, ge=0, le=100)
    irbpnr_rate: Decimal = Field(0.00, ge=0, le=100)
    
    # Configuración de facturación
    invoice_prefix: str = Field("001", max_length=10)
    invoice_sequence: int = Field(1, ge=1)
    invoice_footer: Optional[str] = None
    
    # Configuración del sistema
    currency: str = Field("USD", max_length=3)
    language: str = Field("es", max_length=5)
    timezone: str = Field("America/Guayaquil", max_length=50)
    
    # Configuración de reportes
    logo_path: Optional[str] = None
    signature_path: Optional[str] = None
    
    @validator('ruc')
    def validate_ruc(cls, v):
        if not v.isdigit() or len(v) != 13:
            raise ValueError('El RUC debe tener exactamente 13 dígitos')
        return v


class CompanyConfigCreate(CompanyConfigBase):
    pass


class CompanyConfigUpdate(BaseModel):
    company_name: Optional[str] = Field(None, min_length=2, max_length=255)
    ruc: Optional[str] = Field(None, min_length=13, max_length=13)
    address: Optional[str] = Field(None, min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = None
    website: Optional[str] = None
    iva_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    ice_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    irbpnr_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    invoice_prefix: Optional[str] = Field(None, max_length=10)
    invoice_sequence: Optional[int] = Field(None, ge=1)
    invoice_footer: Optional[str] = None
    currency: Optional[str] = Field(None, max_length=3)
    language: Optional[str] = Field(None, max_length=5)
    timezone: Optional[str] = Field(None, max_length=50)
    logo_path: Optional[str] = None
    signature_path: Optional[str] = None
    is_active: Optional[bool] = None
    
    @validator('ruc')
    def validate_ruc(cls, v):
        if v is not None:
            if not v.isdigit() or len(v) != 13:
                raise ValueError('El RUC debe tener exactamente 13 dígitos')
        return v


class CompanyConfigResponse(CompanyConfigBase, IDMixin, TimestampMixin, BaseSchema):
    is_active: bool
