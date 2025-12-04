from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List
from datetime import datetime
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.core.security import is_valid_ecuadorian_id, is_valid_ecuadorian_ruc


class SellerBase(BaseModel):
    identification: str = Field(..., min_length=10, max_length=13)
    seller_type: Optional[str] = None
    full_name: str = Field(..., min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    
    # Ubicación
    province: Optional[str] = Field(None, max_length=100)
    canton: Optional[str] = Field(None, max_length=100)
    parish: Optional[str] = Field(None, max_length=100)
    
    # Contactos múltiples
    addresses: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    emails: List[EmailStr] = Field(default_factory=list)
    primary_address_index: Optional[int] = None
    primary_phone_index: Optional[int] = None
    primary_email_index: Optional[int] = None
    
    # Información fiscal
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = Field(None, max_length=20)
    tax_email: Optional[EmailStr] = None
    
    # Configuración de facturación
    is_taxpayer: bool = True
    retention_percentage: int = Field(0, ge=0, le=100)
    
    # Metadatos
    notes: Optional[str] = None
    is_active: bool = True
    
    @validator('identification')
    def validate_identification(cls, v):
        if len(v) == 10:
            if not is_valid_ecuadorian_id(v):
                raise ValueError('Cédula inválida')
        elif len(v) == 13:
            if not is_valid_ecuadorian_ruc(v):
                raise ValueError('RUC inválido')
        else:
            raise ValueError('La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)')
        return v
    
    @validator('business_name')
    def validate_business_name(cls, v, values):
        if values.get('seller_type') == "persona_juridica" and not v:
            raise ValueError('El nombre comercial es requerido para personas jurídicas')
        return v


class SellerCreate(SellerBase):
    pass


class SellerUpdate(BaseModel):
    identification: Optional[str] = Field(None, min_length=10, max_length=13)
    seller_type: Optional[str] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    
    # Ubicación
    province: Optional[str] = Field(None, max_length=100)
    canton: Optional[str] = Field(None, max_length=100)
    parish: Optional[str] = Field(None, max_length=100)
    
    # Contactos múltiples
    addresses: Optional[List[str]] = None
    phones: Optional[List[str]] = None
    emails: Optional[List[EmailStr]] = None
    primary_address_index: Optional[int] = None
    primary_phone_index: Optional[int] = None
    primary_email_index: Optional[int] = None
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = Field(None, max_length=20)
    tax_email: Optional[EmailStr] = None
    is_taxpayer: Optional[bool] = None
    retention_percentage: Optional[int] = Field(None, ge=0, le=100)
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    
    @validator('identification')
    def validate_identification(cls, v):
        if v is not None:
            if len(v) == 10:
                if not is_valid_ecuadorian_id(v):
                    raise ValueError('Cédula inválida')
            elif len(v) == 13:
                if not is_valid_ecuadorian_ruc(v):
                    raise ValueError('RUC inválido')
            else:
                raise ValueError('La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)')
        return v


class SellerResponse(BaseModel):
    """Esquema de respuesta para vendedores sin validación de identificación"""
    id: int
    identification: str
    seller_type: str
    full_name: str
    business_name: Optional[str] = None
    
    # Ubicación
    province: Optional[str] = None
    canton: Optional[str] = None
    parish: Optional[str] = None
    
    # Contactos múltiples
    addresses: List[str] = []
    phones: List[str] = []
    emails: List[EmailStr] = []
    primary_address_index: Optional[int] = None
    primary_phone_index: Optional[int] = None
    primary_email_index: Optional[int] = None
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = None
    tax_email: Optional[str] = None
    is_taxpayer: bool
    retention_percentage: int
    is_active: bool
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    @property
    def display_name(self) -> str:
        if self.seller_type == "persona_juridica" and self.business_name:
            return self.business_name
        return self.full_name
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class SellerSearch(BaseModel):
    search: Optional[str] = None
    seller_type: Optional[str] = None
    is_taxpayer: Optional[bool] = None
    is_active: Optional[bool] = None


class SellerLogin(BaseModel):
    """Schema para login de vendedores"""
    email: EmailStr
    password: str  # La contraseña será la identificación del vendedor


class SellerToken(BaseModel):
    """Schema para tokens de vendedores"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class SellerSummary(BaseModel):
    """Resumen del vendedor para respuesta de login"""
    id: int
    identification: str
    full_name: str
    business_name: Optional[str] = None
    company_id: int
    is_active: bool
    emails: List[EmailStr] = []


class SellerLoginResponse(BaseModel):
    """Respuesta completa del login de vendedores"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    seller: SellerSummary

