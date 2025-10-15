from pydantic import BaseModel, Field, condecimal
from typing import Optional, List
from datetime import date, datetime


class EmployeeBase(BaseModel):
    first_name: str
    last_name: str
    identification: str
    position: Optional[str] = None
    salary: condecimal(max_digits=12, decimal_places=2)
    start_date: date
    end_date: Optional[date] = None


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    identification: Optional[str] = None
    position: Optional[str] = None
    salary: Optional[condecimal(max_digits=12, decimal_places=2)] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class EmployeeResponse(EmployeeBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PayrollDetailBase(BaseModel):
    employee_id: int
    gross: condecimal(max_digits=12, decimal_places=2)
    deductions: condecimal(max_digits=12, decimal_places=2) = 0
    net: condecimal(max_digits=12, decimal_places=2)


class PayrollDetailCreate(PayrollDetailBase):
    pass


class PayrollBase(BaseModel):
    period: str = Field(..., pattern="^[0-9]{4}-[0-9]{2}$")
    status: str = Field("draft", pattern="^(draft|approved)$")
    details: List[PayrollDetailCreate]


class PayrollCreate(PayrollBase):
    pass


class PayrollUpdate(BaseModel):
    period: Optional[str] = Field(None, pattern="^[0-9]{4}-[0-9]{2}$")
    status: Optional[str] = Field(None, pattern="^(draft|approved)$")
    details: Optional[List[PayrollDetailCreate]] = None


class PayrollDetailResponse(PayrollDetailBase):
    id: int

    class Config:
        from_attributes = True


class PayrollResponse(PayrollBase):
    id: int
    total_gross: condecimal(max_digits=14, decimal_places=2)
    total_net: condecimal(max_digits=14, decimal_places=2)
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


