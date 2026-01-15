from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal
from datetime import date, datetime
from app.schemas.common import IDMixin, TimestampMixin, BaseSchema
from app.models.retention import RetentionStatus
from app.schemas.supplier import SupplierResponse


# RetentionType Schemas
class RetentionTypeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(..., description="e.g., VAT, Income Tax")
    percentage: Decimal = Field(..., ge=0, le=100)
    sri_code: str = Field(..., min_length=1, max_length=20)
    point_emission_id: Optional[int] = None


class RetentionTypeCreate(RetentionTypeBase):
    pass


class RetentionTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    type: Optional[str] = None
    percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    sri_code: Optional[str] = None
    point_emission_id: Optional[int] = None


class RetentionTypeResponse(RetentionTypeBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int


# RetentionItem Schemas
class RetentionItemBase(BaseModel):
    retention_type_id: int
    tax_base: Decimal = Field(..., ge=0)
    percentage: Decimal = Field(..., ge=0, le=100)
    retained_value: Decimal = Field(..., ge=0)


class RetentionItemCreate(RetentionItemBase):
    pass


class RetentionItemResponse(RetentionItemBase, IDMixin, BaseSchema):
    retention_type: Optional[RetentionTypeResponse] = None


# Retention Schemas
class RetentionBase(BaseModel):
    point_emission_id: Optional[int] = None
    payment_form_id: Optional[int] = None
    supplier_id: int
    purchase_id: Optional[int] = None
    issue_date: date
    subtotal: Decimal = Field(Decimal("0"), ge=0)
    taxable_total: Decimal = Field(Decimal("0"), ge=0)
    replaceable_total: Decimal = Field(Decimal("0"), ge=0)
    iva: Decimal = Field(Decimal("0"), ge=0)


class RetentionCreate(RetentionBase):
    items: List[RetentionItemCreate]


class RetentionUpdate(BaseModel):
    status: Optional[RetentionStatus] = None
    no_authorization: Optional[str] = None
    xml_content: Optional[str] = None
    sri_message: Optional[str] = None


class RetentionStatusUpdate(BaseModel):
    status: RetentionStatus
    ambient: Optional[int] = Field(2, description="1 para pruebas, 2 para producción")


class PurchaseShortResponse(BaseModel):
    id: int
    invoice_number: str
    issue_date: date
    total_amount: Decimal
    status: str

    class Config:
        from_attributes = True



class RetentionResponse(RetentionBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    no_authorization: Optional[str] = None
    access_code: Optional[str] = None
    authorized_date: Optional[datetime] = None
    status: RetentionStatus
    sri_message: Optional[str] = None
    created_by: int
    updated_by: Optional[int] = None
    items: List[RetentionItemResponse] = []
    
    # Expanded Info
    supplier: Optional[SupplierResponse] = None
    purchase: Optional[PurchaseShortResponse] = None
    
    class Config:
        from_attributes = True


class RetentionSearch(BaseModel):
    search: Optional[str] = None
    supplier_id: Optional[int] = None
    status: Optional[RetentionStatus] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
