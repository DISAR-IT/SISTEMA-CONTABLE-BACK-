from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from decimal import Decimal
from app.models.vehicle import VehicleType, FuelType, TransmissionType
from app.schemas.common import BaseSchema


class VehicleBase(BaseModel):
    license_plate: str = Field(..., min_length=1, max_length=20, description="License plate number")
    brand: str = Field(..., min_length=1, max_length=100, description="Vehicle brand/commercial name")
    model: str = Field(..., min_length=1, max_length=100, description="Vehicle model")
    manufacturing_year: int = Field(..., ge=1900, le=2100, description="Manufacturing year")
    vehicle_type: VehicleType = Field(..., description="Type of vehicle")
    color: Optional[str] = Field(None, max_length=50, description="Vehicle color")
    fuel_type: FuelType = Field(..., description="Type of fuel")
    engine_capacity: Optional[Decimal] = Field(None, ge=0, description="Engine capacity in liters/cc")
    transmission: TransmissionType = Field(..., description="Transmission type")
    notes: Optional[str] = Field(None, description="Additional notes")
    
    @validator('manufacturing_year')
    def validate_manufacturing_year(cls, v):
        current_year = datetime.now().year
        if v > current_year + 1:  # Allow one year in advance for new models
            raise ValueError(f'Manufacturing year cannot be greater than {current_year + 1}')
        return v


class VehicleCreate(VehicleBase):
    client_id: int = Field(..., description="Client ID that owns the vehicle")


class VehicleUpdate(BaseModel):
    license_plate: Optional[str] = Field(None, min_length=1, max_length=20, description="License plate number")
    brand: Optional[str] = Field(None, min_length=1, max_length=100, description="Vehicle brand/commercial name")
    model: Optional[str] = Field(None, min_length=1, max_length=100, description="Vehicle model")
    manufacturing_year: Optional[int] = Field(None, ge=1900, le=2100, description="Manufacturing year")
    vehicle_type: Optional[VehicleType] = Field(None, description="Type of vehicle")
    color: Optional[str] = Field(None, max_length=50, description="Vehicle color")
    fuel_type: Optional[FuelType] = Field(None, description="Type of fuel")
    engine_capacity: Optional[Decimal] = Field(None, ge=0, description="Engine capacity in liters/cc")
    transmission: Optional[TransmissionType] = Field(None, description="Transmission type")
    is_active: Optional[bool] = Field(None, description="Active status")
    notes: Optional[str] = Field(None, description="Additional notes")
    
    @validator('manufacturing_year')
    def validate_manufacturing_year(cls, v):
        if v is not None:
            current_year = datetime.now().year
            if v > current_year + 1:
                raise ValueError(f'Manufacturing year cannot be greater than {current_year + 1}')
        return v


class VehicleResponse(BaseModel):
    id: int
    company_id: int
    client_id: int
    license_plate: str
    brand: str
    model: str
    manufacturing_year: int
    vehicle_type: VehicleType
    color: Optional[str] = None
    fuel_type: FuelType
    engine_capacity: Optional[Decimal] = None
    transmission: TransmissionType
    is_active: bool
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v) if v else None
        }


class VehicleSearch(BaseModel):
    search: Optional[str] = Field(None, description="Search term for license plate, brand, or model")
    client_id: Optional[int] = Field(None, description="Filter by client ID")
    vehicle_type: Optional[VehicleType] = Field(None, description="Filter by vehicle type")
    fuel_type: Optional[FuelType] = Field(None, description="Filter by fuel type")
    is_active: Optional[bool] = Field(None, description="Filter by active status")
