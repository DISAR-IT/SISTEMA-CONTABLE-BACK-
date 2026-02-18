from pydantic import BaseModel, Field, model_validator
from typing import Optional, ForwardRef, List, Any
from decimal import Decimal
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.models.common import TaxType
from typing import Literal


class StockMovementBase(BaseModel):
    # Para respuestas permitimos también 'ADJUSTMENT'
    type: Literal["INPUT", "OUTPUT", "ADJUSTMENT"]
    quantity: int = Field(..., gt=0)
    reference: Optional[str] = Field(None, max_length=100)
    note: Optional[str] = None
    product_id: Optional[int] = None


class StockMovementCreate(StockMovementBase):
    # En creación de movimientos normales solo permitimos INPUT/OUTPUT
    type: Literal["INPUT", "OUTPUT"]
    product_id: int


class StockMovementResponse(StockMovementBase, IDMixin, TimestampMixin):
    product_id: int


class StockAdjustmentRequest(BaseModel):
    """Solicitud de ajuste de inventario.
    Casos de uso:
    - Ajuste por diferencia física
    - Corrección por error humano
    - Pérdida o sobrante detectado en auditoría
    """

    new_stock: int = Field(..., ge=0)
    reason: Optional[str] = None


class ProductCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: bool = True
    purchase_iva_account_id: Optional[int] = None
    purchase_iva_0_account_id: Optional[int] = None
    sale_iva_account_id: Optional[int] = None
    sale_iva_0_account_id: Optional[int] = None
    cost_account_id: Optional[int] = None


class ProductCategoryCreate(ProductCategoryBase):
    pass


class ProductCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_active: Optional[bool] = None
    purchase_iva_account_id: Optional[int] = None
    purchase_iva_0_account_id: Optional[int] = None
    sale_iva_account_id: Optional[int] = None
    sale_iva_0_account_id: Optional[int] = None
    cost_account_id: Optional[int] = None


class ProductCategoryResponse(ProductCategoryBase, IDMixin, TimestampMixin, BaseSchema):
    # Account Details
    purchase_iva_account_code: Optional[str] = None
    purchase_iva_account_name: Optional[str] = None

    purchase_iva_0_account_code: Optional[str] = None
    purchase_iva_0_account_name: Optional[str] = None

    sale_iva_account_code: Optional[str] = None
    sale_iva_account_name: Optional[str] = None

    sale_iva_0_account_code: Optional[str] = None
    sale_iva_0_account_name: Optional[str] = None

    cost_account_code: Optional[str] = None
    cost_account_name: Optional[str] = None

    class Config:
        from_attributes = True

    @model_validator(mode="before")
    @classmethod
    def flatten_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return cls.ORMProxy(data)
        return data

    class ORMProxy:
        def __init__(self, obj):
            self._obj = obj

        def __getattr__(self, name):
            # Helper para obtener codigo y nombre de cuenta de forma segura
            def get_account_data(rel_name, attr):
                rel = getattr(self._obj, rel_name, None)
                return getattr(rel, attr, None) if rel else None

            # Mapping fields to relationships
            mapping = {
                "purchase_iva_account_code": ("purchase_iva_account", "code"),
                "purchase_iva_account_name": ("purchase_iva_account", "name"),
                "purchase_iva_0_account_code": ("purchase_iva_0_account", "code"),
                "purchase_iva_0_account_name": ("purchase_iva_0_account", "name"),
                "sale_iva_account_code": ("sale_iva_account", "code"),
                "sale_iva_account_name": ("sale_iva_account", "name"),
                "sale_iva_0_account_code": ("sale_iva_0_account", "code"),
                "sale_iva_0_account_name": ("sale_iva_0_account", "name"),
                "cost_account_code": ("cost_account", "code"),
                "cost_account_name": ("cost_account", "name"),
            }

            if name in mapping:
                rel_name, attr = mapping[name]
                return get_account_data(rel_name, attr)

            return getattr(self._obj, name)


class ProductBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    barcode: Optional[str] = Field(None, max_length=50)
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    category_id: Optional[int] = None
    unit_price: Decimal = Field(..., ge=0)
    currency: str = Field("USD", max_length=3)
    apply_iva: bool = True
    apply_ice: bool = False
    description_ice: Optional[str] = None
    apply_irbpnr: bool = False
    tax_type: TaxType = TaxType.FIFTEEN
    ice_item_id: Optional[int] = Field(
        None, description="ID del ICE Item asociado (opcional)"
    )
    stock_quantity: int = Field(0, ge=0)
    min_stock: int = Field(0, ge=0)
    max_stock: Optional[int] = Field(None, ge=0)
    unit_measure: str = Field("UN", max_length=20)
    peso: Optional[Decimal] = Field(None, ge=0, description="Peso del producto")
    is_active: bool = True


class ProductCreate(ProductBase):
    # category_id es opcional, si no se proporciona se usará una categoría por defecto
    category_id: Optional[int] = Field(
        None, description="ID de la categoría del producto"
    )


class ProductUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    barcode: Optional[str] = Field(None, max_length=50)
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    category_id: Optional[int] = None
    unit_price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    apply_iva: Optional[bool] = None
    apply_ice: Optional[bool] = None
    description_ice: Optional[str] = None
    apply_irbpnr: Optional[bool] = None
    tax_type: Optional[TaxType] = None
    ice_item_id: Optional[int] = None
    stock_quantity: Optional[int] = Field(None, ge=0)
    min_stock: Optional[int] = Field(None, ge=0)
    max_stock: Optional[int] = Field(None, ge=0)
    unit_measure: Optional[str] = Field(None, max_length=20)
    peso: Optional[Decimal] = Field(None, ge=0)
    is_active: Optional[bool] = None


class ProductResponse(ProductBase, IDMixin, TimestampMixin, BaseSchema):
    category: Optional[ProductCategoryResponse] = None
    total_stock: Optional[Decimal] = None
    prices: Optional[List["ProductPriceResponse"]] = None

    class Config:
        from_attributes = True


class ProductSearch(BaseModel):
    search: Optional[str] = None
    category_id: Optional[int] = None
    is_active: Optional[bool] = None
    needs_restock: Optional[bool] = None


# Importar ProductPriceResponse para evitar referencias circulares
from app.schemas.price_type import ProductPriceResponse

# Actualizar las referencias circulares
ProductResponse.model_rebuild()


# ProductSupplier Schemas
class ProductSupplierBase(BaseModel):
    product_id: int = Field(..., description="Product ID")
    supplier_id: int = Field(..., description="Supplier ID")
    purchase_price: Decimal = Field(
        ..., ge=0, description="Purchase price from supplier"
    )
    is_primary: bool = Field(
        default=False, description="Whether this is the primary supplier"
    )


class ProductSupplierCreate(ProductSupplierBase):
    pass


class ProductSupplierUpdate(BaseModel):
    supplier_id: Optional[int] = Field(None, description="Supplier ID")
    purchase_price: Optional[Decimal] = Field(
        None, ge=0, description="Purchase price from supplier"
    )
    is_primary: Optional[bool] = Field(
        None, description="Whether this is the primary supplier"
    )


class ProductSupplierResponse(ProductSupplierBase, IDMixin, TimestampMixin, BaseSchema):
    supplier: Optional[dict] = None

    class Config:
        from_attributes = True
