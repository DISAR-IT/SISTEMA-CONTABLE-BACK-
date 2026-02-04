from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal
import enum


class DownloadableType(str, enum.Enum):
    """Tipos de documentos descargables"""
    INVOICES = "invoices"
    CREDIT_NOTES = "credit_notes"
    RETENTIONS = "retentions"
    PURCHASES = "purchases"
    REFERRAL_GUIDES = "referral_guides"
    SALES_NOTES = "sales_notes"
    SUPPLIER_CREDIT_NOTES = "supplier_credit_notes"


class DownloadableSearch(BaseModel):
    """Parámetros de búsqueda para documentos descargables"""
    document_type: DownloadableType = Field(..., description="Tipo de documento a consultar")
    date_from: Optional[date] = Field(None, description="Fecha inicial (fecha de emisión)")
    date_to: Optional[date] = Field(None, description="Fecha final (fecha de emisión)")
    search: Optional[str] = Field(None, description="Búsqueda por número de documento o notas")


# Schemas de respuesta para items de cada documento

class InvoiceItemDownloadable(BaseModel):
    """Item de factura"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percentage: Decimal
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class CreditNoteItemDownloadable(BaseModel):
    """Item de nota de crédito"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percentage: Decimal
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class RetentionItemDownloadable(BaseModel):
    """Item de retención"""
    id: int
    retention_type_id: int
    tax_base: Decimal
    percentage: Decimal
    retained_value: Decimal
    
    class Config:
        from_attributes = True


class PurchaseItemDownloadable(BaseModel):
    """Item de compra"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percentage: Decimal
    is_transit: bool
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class ReferralGuideItemDownloadable(BaseModel):
    """Item de guía de remisión"""
    id: int
    product_id: int
    code: Optional[str] = None
    name: Optional[str] = None
    quantity: int
    unit_measure: Optional[str] = None
    
    class Config:
        from_attributes = True


class SalesNoteItemDownloadable(BaseModel):
    """Item de nota de venta"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percentage: Decimal
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


class SupplierCreditNoteItemDownloadable(BaseModel):
    """Item de nota de crédito de proveedor"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percentage: Decimal
    subtotal: Decimal
    iva_amount: Decimal
    ice_amount: Decimal
    irbpnr_amount: Decimal
    total_amount: Decimal
    
    class Config:
        from_attributes = True


# Schemas de respuesta para cada tipo de documento

class InvoiceDownloadable(BaseModel):
    """Respuesta simplificada de factura para descargables"""
    id: int
    invoice_number: str
    client_name: Optional[str] = None
    issue_date: date
    due_date: date
    status: str
    
    # Subtotales por tipo de IVA
    subtotal_15: Decimal = Decimal("0.00")
    subtotal_5: Decimal = Decimal("0.00")
    subtotal_0: Decimal = Decimal("0.00")
    subtotal_objeto: Decimal = Decimal("0.00")
    subtotal_exento: Decimal = Decimal("0.00")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Decimal("0.00")
    iva_amount_5: Decimal = Decimal("0.00")
    ice_amount: str = "0"
    irbpnr_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    
    total_amount: Decimal
    access_code: Optional[str] = None
    no_authorization: Optional[str] = None
    xml_content: Optional[str] = None
    created_at: datetime
    items: List[InvoiceItemDownloadable] = []
    
    class Config:
        from_attributes = True


class CreditNoteDownloadable(BaseModel):
    """Respuesta simplificada de nota de crédito para descargables"""
    id: int
    credit_note_number: str
    document_type: str  # "invoice" o "sales_note"
    issue_date: date
    due_date: date
    status: str
    
    # Subtotales por tipo de IVA
    subtotal_15: Decimal = Decimal("0.00")
    subtotal_5: Decimal = Decimal("0.00")
    subtotal_0: Decimal = Decimal("0.00")
    subtotal_objeto: Decimal = Decimal("0.00")
    subtotal_exento: Decimal = Decimal("0.00")
    subtotal_sin_impuestos: Decimal = Decimal("0.00")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Decimal("0.00")
    iva_amount_5: Decimal = Decimal("0.00")
    ice_amount: str = "0"
    irbpnr_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    
    total_amount: Decimal
    access_code: Optional[str] = None
    no_authorization: Optional[str] = None
    xml_content: Optional[str] = None
    created_at: datetime
    items: List[CreditNoteItemDownloadable] = []
    
    class Config:
        from_attributes = True


class RetentionDownloadable(BaseModel):
    """Respuesta simplificada de retención para descargables"""
    id: int
    supplier_name: Optional[str] = None
    issue_date: date
    status: str
    subtotal: Decimal
    taxable_total: Decimal
    access_code: Optional[str] = None
    no_authorization: Optional[str] = None
    xml_content: Optional[str] = None
    authorized_date: Optional[datetime] = None
    created_at: datetime
    items: List[RetentionItemDownloadable] = []
    
    class Config:
        from_attributes = True


class PurchaseDownloadable(BaseModel):
    """Respuesta simplificada de compra para descargables"""
    id: int
    invoice_number: str
    supplier_name: Optional[str] = None
    issue_date: date
    due_date: date
    status: str
    
    # Subtotales por tipo de IVA
    subtotal_15: Decimal = Decimal("0.00")
    subtotal_5: Decimal = Decimal("0.00")
    subtotal_0: Decimal = Decimal("0.00")
    subtotal_objeto: Decimal = Decimal("0.00")
    subtotal_exento: Decimal = Decimal("0.00")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Decimal("0.00")
    iva_amount_5: Decimal = Decimal("0.00")
    ice_amount: str = "0"
    irbpnr_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    
    total_amount: Decimal
    authorization_number: Optional[str] = None
    created_at: datetime
    items: List[PurchaseItemDownloadable] = []
    
    class Config:
        from_attributes = True


class ReferralGuideDownloadable(BaseModel):
    """Respuesta simplificada de guía de remisión para descargables"""
    id: int
    sequential: str
    type: str
    issue_date: date
    start_date: date
    end_date: date
    client_name: Optional[str] = None
    supplier_name: Optional[str] = None
    status: str
    sri_status: str
    access_code: Optional[str] = None
    authorization_date: Optional[date] = None
    created_at: datetime
    items: List[ReferralGuideItemDownloadable] = []
    
    class Config:
        from_attributes = True


class SalesNoteDownloadable(BaseModel):
    """Respuesta simplificada de nota de venta para descargables"""
    id: int
    sales_note_number: str
    client_name: Optional[str] = None
    issue_date: date
    due_date: date
    status: str
    
    # Subtotales por tipo de IVA
    subtotal_15: Decimal = Decimal("0.00")
    subtotal_5: Decimal = Decimal("0.00")
    subtotal_0: Decimal = Decimal("0.00")
    subtotal_objeto: Decimal = Decimal("0.00")
    subtotal_exento: Decimal = Decimal("0.00")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Decimal("0.00")
    iva_amount_5: Decimal = Decimal("0.00")
    ice_amount: str = "0"
    irbpnr_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    
    total_amount: Decimal
    created_at: datetime
    items: List[SalesNoteItemDownloadable] = []
    
    class Config:
        from_attributes = True


class SupplierCreditNoteDownloadable(BaseModel):
    """Respuesta simplificada de nota de crédito de proveedor para descargables"""
    id: int
    credit_note_number: str
    document_type: str  # "purchase"
    supplier_name: Optional[str] = None
    issue_date: date
    due_date: date
    status: str
    
    # Subtotales por tipo de IVA
    subtotal_15: Decimal = Decimal("0.00")
    subtotal_5: Decimal = Decimal("0.00")
    subtotal_0: Decimal = Decimal("0.00")
    subtotal_objeto: Decimal = Decimal("0.00")
    subtotal_exento: Decimal = Decimal("0.00")
    subtotal_sin_impuestos: Decimal = Decimal("0.00")
    
    # Montos de impuestos
    iva_amount_15: Decimal = Decimal("0.00")
    iva_amount_5: Decimal = Decimal("0.00")
    ice_amount: str = "0"
    irbpnr_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    
    total_amount: Decimal
    authorization_number: Optional[str] = None
    access_code: Optional[str] = None
    no_authorization: Optional[str] = None
    xml_content: Optional[str] = None
    created_at: datetime
    items: List[SupplierCreditNoteItemDownloadable] = []
    
    class Config:
        from_attributes = True
