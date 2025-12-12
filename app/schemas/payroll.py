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
    
    # New fields
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    account_type: Optional[str] = None
    contract_type: Optional[str] = None
    iess_contribution: bool = True
    work_hours: int = 8
    has_disability_card: bool = False
    disability_type: Optional[str] = None
    disability_percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    province: Optional[str] = None
    canton: Optional[str] = None
    parish: Optional[str] = None
    utilities: bool = True
    fourteenth_salary: bool = True
    thirteenth_salary: bool = True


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
    
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    account_type: Optional[str] = None
    contract_type: Optional[str] = None
    iess_contribution: Optional[bool] = None
    work_hours: Optional[int] = None
    has_disability_card: Optional[bool] = None
    disability_type: Optional[str] = None
    disability_percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    province: Optional[str] = None
    canton: Optional[str] = None
    parish: Optional[str] = None
    utilities: Optional[bool] = None
    fourteenth_salary: Optional[bool] = None
    thirteenth_salary: Optional[bool] = None


class EmployeeResponse(EmployeeBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class VacationCreate(BaseModel):
    start_date: date
    end_date: date
    observations: Optional[str] = None


class VacationResponse(VacationCreate):
    id: int
    days_taken: int
    created_at: datetime

    class Config:
        from_attributes = True


class VacationUpdate(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    observations: Optional[str] = None


class VacationSummary(BaseModel):
    years_worked_str: str # e.g. "X years, Y months, Z days"
    accumulated_days: float
    taken_days: int
    available_days: float
    vacations: List[VacationResponse] = []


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


