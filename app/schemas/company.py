from pydantic import BaseModel, EmailStr, validator
from typing import Optional
from datetime import datetime


class CompanyBase(BaseModel):
    name: str
    slug: str
    ruc: str
    address: str
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    website: Optional[str] = None
    
    # Configuración de impuestos
    iva_rate: int = 12
    ice_rate: int = 0
    irbpnr_rate: int = 0
    
    # Configuración de facturación
    invoice_prefix: str = "001"
    invoice_sequence: int = 1
    invoice_footer: Optional[str] = None
    
    # Configuración del sistema
    currency: str = "USD"
    language: str = "es"
    timezone: str = "America/Guayaquil"
    
    # Configuración de reportes
    logo_path: Optional[str] = None
    signature_path: Optional[str] = None
    
    # Estado de la empresa
    is_active: bool = True
    is_verified: bool = False
    subscription_plan: str = "basic"
    
    @validator('slug')
    def validate_slug(cls, v):
        if not v.isalnum() and not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError('El slug debe contener solo letras, números, guiones y guiones bajos')
        return v.lower()
    
    @validator('ruc')
    def validate_ruc(cls, v):
        if not v.isdigit() or len(v) != 13:
            raise ValueError('El RUC debe tener exactamente 13 dígitos')
        return v


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    website: Optional[str] = None
    
    # Configuración de impuestos
    iva_rate: Optional[int] = None
    ice_rate: Optional[int] = None
    irbpnr_rate: Optional[int] = None
    
    # Configuración de facturación
    invoice_prefix: Optional[str] = None
    invoice_sequence: Optional[int] = None
    invoice_footer: Optional[str] = None
    
    # Configuración del sistema
    currency: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    
    # Configuración de reportes
    logo_path: Optional[str] = None
    signature_path: Optional[str] = None
    
    # Estado de la empresa
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    subscription_plan: Optional[str] = None


class CompanyInDB(CompanyBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class Company(CompanyInDB):
    pass


class CompanySummary(BaseModel):
    id: int
    name: str
    slug: str
    ruc: str
    is_active: bool
    is_verified: bool
    subscription_plan: str
    created_at: datetime
    
    class Config:
        from_attributes = True
