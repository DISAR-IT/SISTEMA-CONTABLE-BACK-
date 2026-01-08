from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from app.models.work_order import WorkOrderStatus
from app.schemas.common import BaseSchema


class WorkOrderItemBase(BaseModel):
    product_id: Optional[int] = Field(None, description="Product ID (optional)")
    service_id: Optional[int] = Field(None, description="Service ID (optional)")
    warehouse_id: Optional[int] = Field(None, description="Warehouse ID (optional)")
    description: str = Field(..., min_length=1, max_length=500, description="Item description")
    code: Optional[str] = Field(None, max_length=50, description="Product/service code")
    quantity: Decimal = Field(..., gt=0, description="Quantity")
    unit_price: Decimal = Field(..., ge=0, description="Unit price")
    subtotal: Decimal = Field(..., ge=0, description="Subtotal")
    total_amount: Decimal = Field(..., ge=0, description="Total amount")
    
    @validator('service_id')
    def validate_item_type(cls, v, values):
        """At least one of product_id or service_id must be provided, but not both"""
        product_id = values.get('product_id')
        service_id = v
        
        if product_id and service_id:
            raise ValueError('Cannot have both product_id and service_id')
        if not product_id and not service_id:
            raise ValueError('Must provide either product_id or service_id')
        return v


class WorkOrderItemCreate(WorkOrderItemBase):
    pass


class WorkOrderItemUpdate(BaseModel):
    product_id: Optional[int] = Field(None, description="Product ID (optional)")
    service_id: Optional[int] = Field(None, description="Service ID (optional)")
    warehouse_id: Optional[int] = Field(None, description="Warehouse ID (optional)")
    description: Optional[str] = Field(None, min_length=1, max_length=500, description="Item description")
    code: Optional[str] = Field(None, max_length=50, description="Product/service code")
    quantity: Optional[Decimal] = Field(None, gt=0, description="Quantity")
    unit_price: Optional[Decimal] = Field(None, ge=0, description="Unit price")
    subtotal: Optional[Decimal] = Field(None, ge=0, description="Subtotal")
    total_amount: Optional[Decimal] = Field(None, ge=0, description="Total amount")


class WorkOrderItemResponse(BaseModel):
    id: int
    work_order_id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    warehouse_id: Optional[int] = None
    description: str
    code: Optional[str] = None
    quantity: Decimal
    unit_price: Decimal
    subtotal: Decimal
    total_amount: Decimal
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class WorkOrderBase(BaseModel):
    client_id: int = Field(..., description="Client ID")
    vehicle_id: int = Field(..., description="Vehicle ID")
    technician_id: int = Field(..., description="Technician (User) ID")
    start_time: datetime = Field(..., description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time (optional)")
    status: WorkOrderStatus = Field(WorkOrderStatus.IN_PROGRESS, description="Work order status")
    mileage_at_service: Optional[Decimal] = Field(None, ge=0, description="Mileage at service time")
    notes: Optional[str] = Field(None, description="Additional notes")
    technical_notes: Optional[str] = Field(None, description="Technical notes from the service")
    evidences: Optional[List[str]] = Field(None, description="URLs of evidence images")
    items: List[WorkOrderItemCreate] = Field(default_factory=list, description="Work order items")


class WorkOrderCreate(WorkOrderBase):
    pass


class WorkOrderUpdate(BaseModel):
    client_id: Optional[int] = Field(None, description="Client ID")
    vehicle_id: Optional[int] = Field(None, description="Vehicle ID")
    technician_id: Optional[int] = Field(None, description="Technician (User) ID")
    start_time: Optional[datetime] = Field(None, description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time (optional)")
    status: Optional[WorkOrderStatus] = Field(None, description="Work order status")
    mileage_at_service: Optional[Decimal] = Field(None, ge=0, description="Mileage at service time")
    notes: Optional[str] = Field(None, description="Additional notes")
    technical_notes: Optional[str] = Field(None, description="Technical notes from the service")
    evidences: Optional[List[str]] = Field(None, description="URLs of evidence images")
    items: Optional[List[WorkOrderItemCreate]] = Field(None, description="Work order items")


class WorkOrderResponse(BaseModel):
    id: int
    company_id: int
    work_order_number: str
    client_id: int
    vehicle_id: int
    technician_id: int
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    duration_hours: Optional[float] = None
    duration_days: Optional[int] = None
    duration_display: Optional[str] = None
    status: WorkOrderStatus
    mileage_at_service: Optional[Decimal] = None
    total_products: Decimal
    total_services: Decimal
    total_amount: Decimal
    notes: Optional[str] = None
    technical_notes: Optional[str] = None
    evidences: Optional[List[str]] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Optional fields for display (populated by service)
    client_name: Optional[str] = None
    vehicle_plate: Optional[str] = None
    vehicle_brand: Optional[str] = None
    vehicle_model: Optional[str] = None
    technician_name: Optional[str] = None
    
    # Items
    items: List[WorkOrderItemResponse] = []
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class WorkOrderSearch(BaseModel):
    search: Optional[str] = Field(None, description="Search term for work order number")
    client_id: Optional[int] = Field(None, description="Filter by client ID")
    vehicle_id: Optional[int] = Field(None, description="Filter by vehicle ID")
    technician_id: Optional[int] = Field(None, description="Filter by technician ID")
    status: Optional[WorkOrderStatus] = Field(None, description="Filter by status")
    start_date: Optional[datetime] = Field(None, description="Filter by start date (from)")
    end_date: Optional[datetime] = Field(None, description="Filter by start date (to)")
