from typing import Optional
from pydantic import BaseModel
from datetime import datetime


class WarehouseBase(BaseModel):
    name: str
    location: Optional[str] = None
    is_active: bool = True


class WarehouseCreate(WarehouseBase):
    pass


class WarehouseResponse(WarehouseBase):
    id: int
    company_id: int
    created_at: datetime

    class Config:
        from_attributes = True


