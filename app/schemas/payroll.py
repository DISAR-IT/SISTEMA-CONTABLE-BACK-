from pydantic import BaseModel, Field, condecimal, model_validator, computed_field
from typing import Optional, List, Any
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP


class EmployeeBase(BaseModel):
    first_name: str
    last_name: str
    identification: str
    position: Optional[str] = None
    salary: condecimal(max_digits=12, decimal_places=2)
    salary_iees: Optional[condecimal(max_digits=12, decimal_places=2)] = None
    start_date: date
    end_date: Optional[date] = None

    @model_validator(mode='before')
    @classmethod
    def handle_empty_strings_and_mapping(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Map salary_iess to salary_iees if provided
            if "salary_iess" in data and ("salary_iees" not in data or data["salary_iees"] is None):
                data["salary_iees"] = data["salary_iess"]
            
            # Convert empty strings to None and handle rounding
            for key, value in data.items():
                if value == "":
                    data[key] = None
                
                # Round decimals to 2 places
                if key in ["salary", "salary_iees", "disability_percentage"] and value is not None:
                    try:
                        from decimal import Decimal, ROUND_HALF_UP
                        val = Decimal(str(value))
                        data[key] = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    except Exception:
                        pass
        return data
    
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
    salary_iees: Optional[condecimal(max_digits=12, decimal_places=2)] = None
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

    @model_validator(mode='before')
    @classmethod
    def handle_empty_strings_and_mapping(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Map salary_iess to salary_iees if provided
            if "salary_iess" in data and ("salary_iees" not in data or data["salary_iees"] is None):
                data["salary_iees"] = data["salary_iess"]
            
            # Convert empty strings to None and handle rounding
            for key, value in data.items():
                if value == "":
                    data[key] = None
                
                # Round decimals to 2 places
                if key in ["salary", "salary_iees", "disability_percentage"] and value is not None:
                    try:
                        from decimal import Decimal, ROUND_HALF_UP
                        val = Decimal(str(value))
                        data[key] = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    except Exception:
                        pass
        return data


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


# Payroll Period
class PayrollPeriodBase(BaseModel):
    month: int
    year: int
    start_date: date
    end_date: date
    status: str = "draft"


class PayrollPeriodCreate(PayrollPeriodBase):
    point_emission_id: Optional[int] = None


class PayrollPeriodUpdate(BaseModel):
    month: Optional[int] = None
    year: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None


class PayrollPeriodResponse(PayrollPeriodBase):
    id: int
    company_id: int
    point_emission_id: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Employee Obligation
class EmployeeObligationBase(BaseModel):
    type: str
    total_amount: condecimal(max_digits=12, decimal_places=2)
    balance: condecimal(max_digits=12, decimal_places=2)
    installments_number: int
    installment_value: condecimal(max_digits=12, decimal_places=2)
    interest_rate: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    start_date: date
    status: str = "active"
    observation: Optional[str] = None


class EmployeeObligationCreate(EmployeeObligationBase):
    employee_id: int


class EmployeeObligationUpdate(BaseModel):
    type: Optional[str] = None
    total_amount: Optional[condecimal(max_digits=12, decimal_places=2)] = None
    balance: Optional[condecimal(max_digits=12, decimal_places=2)] = None
    installments_number: Optional[int] = None
    installment_value: Optional[condecimal(max_digits=12, decimal_places=2)] = None
    interest_rate: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    status: Optional[str] = None
    observation: Optional[str] = None


class EmployeeObligationResponse(EmployeeObligationBase):
    id: int
    employee_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Obligation Movement
class ObligationMovementResponse(BaseModel):
    id: int
    obligation_id: int
    payroll_period_id: int
    value: condecimal(max_digits=12, decimal_places=2)
    interest: condecimal(max_digits=12, decimal_places=2)
    installment_number: int
    previous_balance: condecimal(max_digits=12, decimal_places=2)
    current_balance: condecimal(max_digits=12, decimal_places=2)

    class Config:
        from_attributes = True


# Payroll Preparation (Pre-calculation)
class PayrollPreparationRubric(BaseModel):
    type: str # income / deduction
    code: str
    description: str
    value: condecimal(max_digits=12, decimal_places=2)
    total: condecimal(max_digits=12, decimal_places=2)
    quantity: Optional[condecimal(max_digits=12, decimal_places=2)] = 1


class PayrollPreparationItem(BaseModel):
    employee_id: int
    first_name: str
    last_name: str
    identification: str
    salary: condecimal(max_digits=12, decimal_places=2)
    salary_iees: condecimal(max_digits=12, decimal_places=2)
    iess_contribution: bool
    
    # Calculated values
    hourly_value: condecimal(max_digits=12, decimal_places=2)
    daily_value: condecimal(max_digits=12, decimal_places=2)
    monthly_value: condecimal(max_digits=12, decimal_places=2)
    days_worked: int = 30
    
    # Pre-calculated Rubrics (Suggested details)
    suggested_details: List[PayrollPreparationRubric]
    obligations: List[EmployeeObligationResponse] = []


class PayrollBulkPreparationResponse(BaseModel):
    employees: List[PayrollPreparationItem]


# Payroll Details
class PayrollDetailBase(BaseModel):
    type: str
    code: str
    description: Optional[str] = None
    quantity: Optional[condecimal(max_digits=12, decimal_places=2)] = 1
    value: condecimal(max_digits=12, decimal_places=2)
    total: condecimal(max_digits=12, decimal_places=2)

    @model_validator(mode='before')
    @classmethod
    def round_decimals(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for field in ["value", "total", "quantity"]:
                if field in data and data[field] is not None:
                    try:
                        val = Decimal(str(data[field]))
                        data[field] = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    except Exception:
                        pass
        return data


class PayrollDetailCreate(PayrollDetailBase):
    pass


class PayrollDetailResponse(PayrollDetailBase):
    id: int

    class Config:
        from_attributes = True


# Payroll
class PayrollBase(BaseModel):
    payroll_period_id: int
    employee_id: int
    point_emission_id: Optional[int] = None
    status: str = "draft"


class PayrollCreate(PayrollBase):
    details: List[PayrollDetailCreate]


class PayrollUpdate(BaseModel):
    status: Optional[str] = None
    details: Optional[List[PayrollDetailCreate]] = None


class PayrollItemCreate(BaseModel):
    employee_id: int
    status: str = "draft"
    details: List[PayrollDetailCreate]


class PayrollBulkCreate(BaseModel):
    payroll_period_id: int
    point_emission_id: Optional[int] = None
    items: List[PayrollItemCreate]


class PayrollResponse(PayrollBase):
    id: int
    total_income: condecimal(max_digits=14, decimal_places=2)
    total_deductions: condecimal(max_digits=14, decimal_places=2)
    total_net: condecimal(max_digits=14, decimal_places=2)
    created_at: datetime
    updated_at: Optional[datetime] = None
    details: List[PayrollDetailResponse] = []
    
    # Internal fields for computation (excluded from output)
    employee: Optional['EmployeeBase'] = Field(default=None, exclude=True)
    payroll_period: Optional['PayrollPeriodBase'] = Field(default=None, exclude=True)

    @computed_field
    def employee_name(self) -> str:
        if hasattr(self, 'employee') and self.employee:
            return f"{self.employee.first_name} {self.employee.last_name}"
        return ""

    @computed_field
    def period_month(self) -> Optional[int]:
        if hasattr(self, 'payroll_period') and self.payroll_period:
            return self.payroll_period.month
        return None

    @computed_field
    def period_year(self) -> Optional[int]:
        if hasattr(self, 'payroll_period') and self.payroll_period:
            return self.payroll_period.year
        return None

    class Config:
        from_attributes = True




class PayrollBulkApprove(BaseModel):
    payroll_ids: List[int]
