from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from app.models.referral_guide import ReferralGuideType, ReferralGuideStatus, ReferralGuideSriStatus
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.schemas.supplier import SupplierResponse
from app.schemas.client import ClientResponse

class ReferralGuideItemBase(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0)
    
class ReferralGuideItemCreate(ReferralGuideItemBase):
    pass

class ReferralGuideItemResponse(ReferralGuideItemBase, IDMixin):
    code: Optional[str] = None
    name: Optional[str] = None
    unit_measure: Optional[str] = None
    
    class Config:
        from_attributes = True

class ReferralGuideBase(BaseModel):
    type: ReferralGuideType
    client_id: Optional[int] = None
    departure_point: Optional[str] = Field(None, max_length=255)
    arrival_point: Optional[str] = Field(None, max_length=255)
    stock_movement_id: Optional[int] = None
    issue_date: date
    start_date: date
    end_date: date
    plate: str = Field(..., max_length=20)
    supplier_id: Optional[int] = None
    invoice_id: Optional[int] = None
    note_sale_id: Optional[int] = Field(None, alias="sales_note_id") # Alias for frontend compatibility if needed
    reason: Optional[str] = Field(None, max_length=255)
    route: Optional[str] = Field(None, max_length=255)

class ReferralGuideCreate(ReferralGuideBase):
    items: List[ReferralGuideItemCreate] = Field(..., min_items=1)

class ReferralGuideUpdate(BaseModel):
    type: Optional[ReferralGuideType] = None
    client_id: Optional[int] = None
    departure_point: Optional[str] = Field(None, max_length=255)
    arrival_point: Optional[str] = Field(None, max_length=255)
    stock_movement_id: Optional[int] = None
    issue_date: Optional[date] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    plate: Optional[str] = Field(None, max_length=20)
    supplier_id: Optional[int] = None
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    reason: Optional[str] = Field(None, max_length=255)
    route: Optional[str] = Field(None, max_length=255)
    status: Optional[ReferralGuideStatus] = None
    sri_status: Optional[ReferralGuideSriStatus] = None

class ReferralGuideResponse(ReferralGuideBase, IDMixin, TimestampMixin, BaseSchema):
    sequential: str
    status: ReferralGuideStatus
    sri_status: ReferralGuideSriStatus
    authorization_date: Optional[date] = None
    access_code: Optional[str] = None
    created_by_user_id: int
    items: List[ReferralGuideItemResponse] = []
    
    
    # Relaciones expandidas para el frontend
    supplier: Optional[SupplierResponse] = None 
    client: Optional[ClientResponse] = None
    # stock_movement: Optional[ProductStockMovementResponse] = None # If such a schema exists
    reference_document: Optional[str] = None # Campo calculado para mostrar TRA - ... o VT - ...

    class Config:
        from_attributes = True

class ReferralGuideSearch(BaseModel):
    search: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[ReferralGuideStatus] = None
    sri_status: Optional[ReferralGuideSriStatus] = None
    client_id: Optional[int] = None
