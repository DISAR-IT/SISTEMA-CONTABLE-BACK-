from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import date, datetime
from app.models.check import CheckStatus


class CheckBase(BaseModel):
    bank_account_id: int
    supplier_id: Optional[int] = None
    purchase_id: Optional[int] = None
    account_payable_id: Optional[int] = None
    check_number: str = Field(..., min_length=1, max_length=50)
    amount: float = Field(..., gt=0)
    issue_date: date
    due_date: date
    notes: Optional[str] = None


class CheckCreate(CheckBase):
    pass


class CheckUpdate(BaseModel):
    check_number: Optional[str] = Field(None, min_length=1, max_length=50)
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None
    # Amount usually shouldn't be changed if it's linked to a document, handled in service


class CheckIssue(BaseModel):
    """Schema for transitioning from DRAFT to ISSUED"""

    pass


class CheckClear(BaseModel):
    """Schema for transitioning from ISSUED to CLEARED"""

    cleared_date: date = Field(default_factory=date.today)


class CheckVoid(BaseModel):
    """Schema for VOID operation"""

    reason: Optional[str] = None


class CheckResponse(CheckBase):
    id: int
    company_id: int
    point_emission_id: Optional[int] = None
    status: CheckStatus
    cleared_date: Optional[date] = None
    journal_id: Optional[int] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    # Relationship previews (optional, can be expanded)
    supplier_name: Optional[str] = None
    bank_account_name: Optional[str] = None

    class Config:
        from_attributes = True


class CheckListResponse(BaseModel):
    items: list[CheckResponse]
    total: int
    page: int
    size: int
