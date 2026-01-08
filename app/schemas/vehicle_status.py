from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from app.models.work_order import WorkOrderStatus
from app.models.oil_change_reminder import ReminderStatus


class VehicleSearchRequest(BaseModel):
    search_type: str = Field(..., description="Type of search: 'client' or 'plate'")
    client_id: Optional[int] = Field(None, description="Client ID (required if search_type is 'client')")
    license_plate: Optional[str] = Field(None, description="License plate (required if search_type is 'plate')")


class VehicleStatusResponse(BaseModel):
    """Vehicle status with basic information"""
    id: int
    client_id: int
    client_name: Optional[str] = None
    client_identification: Optional[str] = None
    license_plate: str
    brand: str
    model: str
    year: Optional[int] = None
    color: Optional[str] = None
    last_service_date: Optional[datetime] = None
    status: str  # active | inactive
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class WorkOrderItemDetail(BaseModel):
    """Work order item detail for history"""
    id: int
    product_id: Optional[int] = None
    service_id: Optional[int] = None
    description: str
    quantity: Decimal
    unit_price: Decimal
    subtotal: Decimal
    total_amount: Decimal
    code: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            Decimal: lambda v: float(v) if v else None
        }


class WorkOrderDetail(BaseModel):
    """Work order detail for vehicle history"""
    id: int
    work_order_number: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    duration_hours: Optional[float] = None
    duration_days: Optional[int] = None
    duration_display: Optional[str] = None
    status: WorkOrderStatus
    technician_id: int
    technician_name: Optional[str] = None
    mileage_at_service: Optional[Decimal] = None
    technical_notes: Optional[str] = None
    total_products: Decimal
    total_services: Decimal
    total_amount: Decimal
    items: List[WorkOrderItemDetail] = []
    created_at: datetime
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class VehicleInfo(BaseModel):
    """Vehicle information for history"""
    id: int
    client_id: int
    client_name: Optional[str] = None
    client_identification: Optional[str] = None
    license_plate: str
    brand: str
    model: str
    year: Optional[int] = None
    color: Optional[str] = None
    current_mileage: Optional[Decimal] = None
    status: str  # active | inactive
    
    class Config:
        from_attributes = True
        json_encoders = {
            Decimal: lambda v: float(v) if v else None
        }


class MileageHistoryItem(BaseModel):
    """Mileage history item"""
    work_order_id: int
    work_order_number: str
    service_date: datetime
    mileage: Decimal
    mileage_difference: Optional[Decimal] = None
    service_description: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class OilChangeReminderResponse(BaseModel):
    """Oil change reminder response"""
    id: int
    vehicle_id: int
    work_order_id: Optional[int] = None
    reminder_date: datetime
    mileage_at_service: Optional[Decimal] = None
    estimated_next_mileage: Optional[Decimal] = None
    oil_change_mileage_interval: Decimal
    is_notified: bool
    status: ReminderStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class VehicleStatusHistoryResponse(BaseModel):
    """Complete vehicle status history"""
    vehicle: VehicleInfo
    work_orders: List[WorkOrderDetail] = []
    oil_change_reminders: List[OilChangeReminderResponse] = []
    mileage_history: List[MileageHistoryItem] = []
    total_services: int = 0
    total_amount: Decimal = 0
    last_service_date: Optional[datetime] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }
