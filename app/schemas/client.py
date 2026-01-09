from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List
from datetime import datetime, date
from app.models.client import ClientType
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.core.security import is_valid_ecuadorian_id, is_valid_ecuadorian_ruc


class ClientBase(BaseModel):
    identification: str = Field(..., min_length=10, max_length=13)
    client_type: ClientType
    full_name: str = Field(..., min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    category_id: Optional[int] = Field(None, description="ID de categoría (opcional)")
    credit_type_id: Optional[int] = Field(None, description="ID de tipo de crédito (opcional)")
    fecha_nacimiento: Optional[date] = Field(None, description="Fecha de nacimiento (opcional)")
    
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
        if values.get('client_type') == ClientType.PERSONA_JURIDICA and not v:
            raise ValueError('El nombre comercial es requerido para personas jurídicas')
        return v


class ClientCreate(ClientBase):
    pass


class ClientUpdate(BaseModel):
    identification: Optional[str] = Field(None, min_length=10, max_length=13)
    client_type: Optional[ClientType] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    category_id: Optional[int] = Field(None, description="ID de categoría (opcional)")
    credit_type_id: Optional[int] = Field(None, description="ID de tipo de crédito (opcional)")
    fecha_nacimiento: Optional[date] = Field(None, description="Fecha de nacimiento (opcional)")
    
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


class ClientResponse(BaseModel):
    """Esquema de respuesta para clientes sin validación de identificación"""
    id: int
    category_id: Optional[int] = None
    credit_type_id: Optional[int] = None
    fecha_nacimiento: Optional[date] = None
    identification: str
    client_type: ClientType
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
    
    primary_address: Optional[str] = None
    
    @property
    def display_name(self) -> str:
        if self.client_type == ClientType.PERSONA_JURIDICA and self.business_name:
            return self.business_name
        return self.full_name
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ClientSearch(BaseModel):
    search: Optional[str] = None
    client_type: Optional[ClientType] = None
    is_taxpayer: Optional[bool] = None
    is_active: Optional[bool] = None
