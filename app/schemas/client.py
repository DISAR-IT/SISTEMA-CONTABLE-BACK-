from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional
from datetime import datetime
from app.models.client import ClientType
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.core.security import is_valid_ecuadorian_id, is_valid_ecuadorian_ruc


class ClientBase(BaseModel):
    company_id: int
    identification: str = Field(..., min_length=10, max_length=13)
    client_type: ClientType
    full_name: str = Field(..., min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    address: str = Field(..., min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    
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
    company_id: Optional[int] = None
    identification: Optional[str] = Field(None, min_length=10, max_length=13)
    client_type: Optional[ClientType] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    address: Optional[str] = Field(None, min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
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
    identification: str
    client_type: ClientType
    full_name: str
    business_name: Optional[str] = None
    address: str
    phone: Optional[str] = None
    email: Optional[str] = None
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
