from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from app.models.service import ServiceCategory
from app.models.common import TaxType
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class ServiceCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: bool = True


class ServiceCategoryCreate(ServiceCategoryBase):
    pass


class ServiceCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ServiceCategoryResponse(ServiceCategoryBase, IDMixin, TimestampMixin, BaseSchema):
    pass


class ServiceBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    category: ServiceCategory = Field(..., description="Categoría del servicio")
    
    # Precios e impuestos
    unit_price: Decimal = Field(..., ge=0, description="Precio unitario del servicio")
    price_external: Optional[Decimal] = Field(None, ge=0, description="Precio externo (opcional)")
    currency: str = Field("USD", max_length=3, description="Moneda del servicio")
    
    # Configuración de impuestos
    apply_iva: bool = Field(True, description="Si aplica IVA")
    apply_ice: bool = Field(False, description="Si aplica ICE")
    description_ice: Optional[str] = Field(None, description="Descripción del ICE")
    apply_irbpnr: bool = Field(False, description="Si aplica IRBPNR")
    tax_type: TaxType = Field(TaxType.FIFTEEN, description="Tipo de impuesto")
    ice_item_id: Optional[int] = Field(None, description="ID del ICE Item asociado (opcional)")
    
    # Peso
    peso: Optional[Decimal] = Field(None, ge=0, description="Peso del servicio")
    
    # Configuración de facturación
    is_active: bool = Field(True, description="Si el servicio está activo")


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    category: Optional[ServiceCategory] = None
    
    # Precios e impuestos
    unit_price: Optional[Decimal] = Field(None, ge=0)
    price_external: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    
    # Configuración de impuestos
    apply_iva: Optional[bool] = None
    apply_ice: Optional[bool] = None
    description_ice: Optional[str] = None
    apply_irbpnr: Optional[bool] = None
    tax_type: Optional[TaxType] = None
    ice_item_id: Optional[int] = None
    
    # Peso
    peso: Optional[Decimal] = Field(None, ge=0)
    
    # Configuración de facturación
    is_active: Optional[bool] = None


class ServiceResponse(ServiceBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    prices: Optional[List['ServicePriceResponse']] = None
    
    @property
    def full_name(self) -> str:
        """Nombre completo del servicio con código"""
        return f"{self.code} - {self.name}"
    
    class Config:
        from_attributes = True


class ServiceSearch(BaseModel):
    search: Optional[str] = None
    category: Optional[ServiceCategory] = None
    is_active: Optional[bool] = None
    apply_iva: Optional[bool] = None
    apply_ice: Optional[bool] = None
    apply_irbpnr: Optional[bool] = None
    tax_type: Optional[TaxType] = None


# Importar ServicePriceResponse para evitar referencias circulares
from app.schemas.price_type import ServicePriceResponse

# Actualizar las referencias circulares
ServiceResponse.model_rebuild()
