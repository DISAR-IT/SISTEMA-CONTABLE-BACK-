from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from app.models.received_voucher import ReceivedVoucherStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin


class ReceivedVoucherItemBase(BaseModel):
    main_code: Optional[str] = Field(None, max_length=50, description="Código del producto/servicio")
    description: str = Field(..., min_length=1, max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount: Decimal = Field(0, ge=0)
    price_without_tax: Decimal = Field(..., ge=0)
    tax_rate_percentage: Decimal = Field(0, ge=0, le=100, description="Porcentaje de IVA (0, 5, 15)")
    tax: Decimal = Field(0, ge=0, description="Monto de IVA")
    product_id: Optional[int] = Field(None, description="ID del producto interno")


class ReceivedVoucherItemCreate(ReceivedVoucherItemBase):
    pass


class ReceivedVoucherItemUpdate(BaseModel):
    main_code: Optional[str] = Field(None, max_length=50)
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    quantity: Optional[Decimal] = Field(None, gt=0)
    unit_price: Optional[Decimal] = Field(None, ge=0)
    discount: Optional[Decimal] = Field(None, ge=0)
    price_without_tax: Optional[Decimal] = Field(None, ge=0)
    tax_rate_percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    tax: Optional[Decimal] = Field(None, ge=0)


class ReceivedVoucherItemResponse(ReceivedVoucherItemBase, IDMixin, BaseSchema):
    created_at: datetime
    product_id: Optional[int] = Field(None, description="ID del producto interno homologado")
    
    class Config:
        from_attributes = True


class ReceivedVoucherBase(BaseModel):
    voucher_type: str = Field(..., max_length=50, description="Tipo de comprobante (Factura, Nota de Crédito, etc.)")
    voucher_series: str = Field(..., max_length=50, description="Serie del comprobante")
    issue_date: date = Field(..., description="Fecha de emisión")
    authorization_number: str = Field(..., max_length=64, description="Clave de acceso")
    authorization_date: datetime = Field(..., description="Fecha de autorización")
    emission_type: Optional[str] = Field(None, max_length=50)
    status: Optional[ReceivedVoucherStatus] = ReceivedVoucherStatus.PENDING
    modified_doc: Optional[str] = Field(None, max_length=50)
    internal_number: Optional[str] = Field(None, max_length=50)
    purchase_type: Optional[str] = Field(None, max_length=100, description="Tipo de compra (Gastos S/R, Inventario, etc.)")
    omission_code_product_service: Optional[str] = Field(None, max_length=50)
    modified_document_number: Optional[str] = Field(None, max_length=50)
    issuer_ruc: str = Field(..., min_length=13, max_length=13, description="RUC del emisor")
    issuer_business_name: str = Field(..., max_length=255, description="Razón social del emisor")
    establishment_address: Optional[str] = Field(None, max_length=500, description="Dirección del establecimiento")
    receiver_identification: str = Field(..., min_length=10, max_length=13, description="RUC o Cédula del receptor")
    value_without_taxes: Decimal = Field(0, ge=0)
    tax: Decimal = Field(0, ge=0)
    total_amount: Decimal = Field(0, ge=0)
    supplier_id: Optional[int] = Field(None, description="ID del proveedor si existe")


class ReceivedVoucherCreate(ReceivedVoucherBase):
    items: List[ReceivedVoucherItemCreate] = Field(default_factory=list)


class ReceivedVoucherUpdate(BaseModel):
    voucher_series: Optional[str] = Field(None, max_length=50)
    issue_date: Optional[date] = None
    status: Optional[ReceivedVoucherStatus] = None
    modified_doc: Optional[str] = Field(None, max_length=50)
    internal_number: Optional[str] = Field(None, max_length=50)
    emission_type: Optional[str] = Field(None, max_length=50)
    purchase_type: Optional[str] = Field(None, max_length=100)
    omission_code_product_service: Optional[str] = Field(None, max_length=50)
    value_without_taxes: Optional[Decimal] = Field(None, ge=0)
    tax: Optional[Decimal] = Field(None, ge=0)
    total_amount: Optional[Decimal] = Field(None, ge=0)
    modified_document_number: Optional[str] = Field(None, max_length=50)
    items: Optional[List[ReceivedVoucherItemCreate]] = None


class ReceivedVoucherResponse(ReceivedVoucherBase, IDMixin, TimestampMixin, BaseSchema):
    supplier_exists: Optional[bool] = Field(None, description="Si el proveedor existe en el sistema")
    items: List[ReceivedVoucherItemResponse] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class ReceivedVoucherSearch(BaseModel):
    """Parámetros de búsqueda para comprobantes recibidos"""
    search: Optional[str] = Field(None, description="Búsqueda por número de documento, RUC emisor, razón social o número de autorización")
    status: Optional[ReceivedVoucherStatus] = None
    date_from: Optional[date] = Field(None, description="Fecha desde")
    date_to: Optional[date] = Field(None, description="Fecha hasta")


class ImportTxtVoucherData(ReceivedVoucherBase):
    """Datos de un comprobante parseado del TXT (y enriquecido con XML)"""
    supplier_exists: Optional[bool] = None
    items: List[ReceivedVoucherItemCreate] = Field(default_factory=list)


class ImportTxtResponse(BaseModel):
    """Respuesta de importación de TXT"""
    success: bool = True
    message: str = "Archivo importado exitosamente"
    data: List[ImportTxtVoucherData]





class SupplierRegistrationResult(BaseModel):
    """Resultado del registro de un proveedor"""
    ruc: str
    success: bool
    supplier_id: Optional[int] = None
    error: Optional[str] = None



class RegisterSuppliersResponse(BaseModel):
    """Respuesta del registro de proveedores"""
    success: bool = True
    message: str = "Proveedores registrados exitosamente"
    data: dict = Field(..., description="Contiene registered, failed y details")


class FetchVoucherRequest(BaseModel):
    """Request para obtener comprobante desde SRI"""
    access_key: str = Field(..., description="Clave de acceso del comprobante")


class HomologateItem(BaseModel):
    item_id: int = Field(..., description="ID del item del voucher (received_voucher_item.id)")
    product_id: Optional[int] = Field(None, description="ID del producto interno para homologar")


class HomologateVoucherRequest(BaseModel):
    items: List[HomologateItem]


class ProcessVouchersRequest(BaseModel):
    voucher_ids: List[int] = Field(..., description="Lista de IDs de vouchers a procesar")


