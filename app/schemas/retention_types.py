from pydantic import BaseModel, Field
from typing import Optional
from decimal import Decimal
from app.schemas.common import IDMixin, TimestampMixin, BaseSchema


class RetentionTypeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(..., description="e.g., VAT, Income Tax")
    percentage: Decimal = Field(..., ge=0, le=100)
    sri_code: str = Field(..., min_length=1, max_length=20)
    point_emission_id: Optional[int] = None
    account_id: Optional[int] = Field(
        None, description="Cuenta contable asociada al tipo de retención"
    )


class RetentionTypeCreate(RetentionTypeBase):
    pass


class RetentionTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    type: Optional[str] = None
    percentage: Optional[Decimal] = Field(None, ge=0, le=100)
    sri_code: Optional[str] = None
    point_emission_id: Optional[int] = None
    account_id: Optional[int] = None


class RetentionTypeResponse(RetentionTypeBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int

    # Account info (flattened for easy consumption)
    account_code: Optional[str] = None
    account_name: Optional[str] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_orm_obj(cls, obj) -> "RetentionTypeResponse":
        return cls(
            id=obj.id,
            company_id=obj.company_id,
            name=obj.name,
            type=obj.type,
            percentage=obj.percentage,
            sri_code=obj.sri_code,
            point_emission_id=obj.point_emission_id,
            account_id=obj.account_id,
            account_code=obj.account.code if obj.account else None,
            account_name=obj.account.name if obj.account else None,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )
