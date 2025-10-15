from pydantic import BaseModel, Field, condecimal
from typing import Optional
from datetime import date, datetime


class FixedAssetBase(BaseModel):
    account_id: int
    code: str
    name: str
    acquisition_date: date
    acquisition_cost: condecimal(max_digits=14, decimal_places=2)
    depreciation_method: str = Field("straight_line", pattern="^(straight_line)$")
    useful_life_years: int
    accumulated_depreciation: condecimal(max_digits=14, decimal_places=2) = 0
    residual_value: condecimal(max_digits=14, decimal_places=2) = 0


class FixedAssetCreate(FixedAssetBase):
    pass


class FixedAssetUpdate(BaseModel):
    account_id: Optional[int] = None
    code: Optional[str] = None
    name: Optional[str] = None
    acquisition_date: Optional[date] = None
    acquisition_cost: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    depreciation_method: Optional[str] = Field(None, pattern="^(straight_line)$")
    useful_life_years: Optional[int] = None
    accumulated_depreciation: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    residual_value: Optional[condecimal(max_digits=14, decimal_places=2)] = None


class FixedAssetResponse(FixedAssetBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


