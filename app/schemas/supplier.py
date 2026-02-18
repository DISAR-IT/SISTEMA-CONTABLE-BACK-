from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.client import ClientType
from app.core.security import is_valid_ecuadorian_id, is_valid_ecuadorian_ruc
from app.schemas.retention_types import RetentionTypeResponse


# ---------------------------------------------------------------------------
# Supplier Group Schemas
# ---------------------------------------------------------------------------


class SupplierGroupBase(BaseModel):
    code: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Unique code for the group within the company",
    )
    name: str = Field(..., min_length=2, max_length=255, description="Group name")
    description: Optional[str] = Field(None, description="Optional description")
    account_id: Optional[int] = Field(
        None, description="General accounting account for the group"
    )
    advance_account_id: Optional[int] = Field(
        None, description="Accounting account for advances/prepayments"
    )
    discount_account_id: Optional[int] = Field(
        None, description="Accounting account for discounts"
    )
    is_active: bool = True


class SupplierGroupCreate(SupplierGroupBase):
    pass


class SupplierGroupUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    account_id: Optional[int] = None
    advance_account_id: Optional[int] = None
    discount_account_id: Optional[int] = None
    is_active: Optional[bool] = None


class SupplierGroupResponse(BaseModel):
    id: int
    company_id: int
    point_emission_id: Optional[int] = None
    code: str
    name: str
    description: Optional[str] = None
    is_active: bool

    # General account
    account_id: Optional[int] = None
    account_code: Optional[str] = None
    account_name: Optional[str] = None

    # Advance account
    advance_account_id: Optional[int] = None
    advance_account_code: Optional[str] = None
    advance_account_name: Optional[str] = None

    # Discount account
    discount_account_id: Optional[int] = None
    discount_account_code: Optional[str] = None
    discount_account_name: Optional[str] = None

    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_orm_obj(cls, obj) -> "SupplierGroupResponse":
        def _account(rel, attr):
            return getattr(rel, attr, None) if rel else None

        return cls(
            id=obj.id,
            company_id=obj.company_id,
            point_emission_id=obj.point_emission_id,
            code=obj.code,
            name=obj.name,
            description=obj.description,
            is_active=obj.is_active,
            account_id=obj.account_id,
            account_code=_account(obj.account, "code"),
            account_name=_account(obj.account, "name"),
            advance_account_id=obj.advance_account_id,
            advance_account_code=_account(obj.advance_account, "code"),
            advance_account_name=_account(obj.advance_account, "name"),
            discount_account_id=obj.discount_account_id,
            discount_account_code=_account(obj.discount_account, "code"),
            discount_account_name=_account(obj.discount_account, "name"),
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )


# ---------------------------------------------------------------------------
# Supplier Schemas
# ---------------------------------------------------------------------------


class SupplierBase(BaseModel):
    company_id: int
    point_emission_id: Optional[int] = None
    identification: str = Field(..., min_length=10, max_length=13)
    client_type: ClientType
    full_name: str = Field(..., min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    address: str = Field(..., min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None

    # Fiscal information
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = Field(None, max_length=20)
    tax_email: Optional[EmailStr] = None

    # Billing configuration
    is_taxpayer: bool = True

    # Group assignment (optional)
    group_id: Optional[int] = None

    # Metadata
    notes: Optional[str] = None

    @validator("identification")
    def validate_identification(cls, v):
        if len(v) == 10:
            if not is_valid_ecuadorian_id(v):
                raise ValueError("Cédula inválida")
        elif len(v) == 13:
            if not is_valid_ecuadorian_ruc(v):
                raise ValueError("RUC inválido")
        else:
            raise ValueError(
                "La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)"
            )
        return v

    @validator("business_name")
    def validate_business_name(cls, v, values):
        if values.get("client_type") == ClientType.PERSONA_JURIDICA and not v:
            raise ValueError("El nombre comercial es requerido para personas jurídicas")
        return v


class SupplierCreate(SupplierBase):
    retention_type_ids: Optional[List[int]] = None


class SupplierUpdate(BaseModel):
    point_emission_id: Optional[int] = None
    identification: Optional[str] = Field(None, min_length=10, max_length=13)
    client_type: Optional[ClientType] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    business_name: Optional[str] = Field(None, max_length=255)
    address: Optional[str] = Field(None, min_length=5)
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = Field(None, max_length=20)
    tax_email: Optional[EmailStr] = None
    is_taxpayer: Optional[bool] = None
    retention_type_ids: Optional[List[int]] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    group_id: Optional[int] = None

    @validator("identification")
    def validate_identification(cls, v):
        if v is not None:
            if len(v) == 10:
                if not is_valid_ecuadorian_id(v):
                    raise ValueError("Cédula inválida")
            elif len(v) == 13:
                if not is_valid_ecuadorian_ruc(v):
                    raise ValueError("RUC inválido")
            else:
                raise ValueError(
                    "La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)"
                )
        return v


class SupplierResponse(BaseModel):
    id: int
    identification: str
    client_type: ClientType
    full_name: str
    business_name: Optional[str] = None
    address: str
    phone: Optional[str] = None
    email: Optional[str] = None
    tax_address: Optional[str] = None
    tax_phone: Optional[str] = None
    tax_email: Optional[str] = None
    is_taxpayer: bool
    retention_types: List[RetentionTypeResponse] = []
    is_active: bool
    notes: Optional[str] = None
    group_id: Optional[int] = None
    group: Optional[SupplierGroupResponse] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
        json_encoders = {datetime: lambda v: v.isoformat()}

    @classmethod
    def model_validate(cls, obj, *args, **kwargs):
        # Handle ORM objects – flatten group relationship
        if not isinstance(obj, dict):
            group_response = None
            if getattr(obj, "group", None) is not None:
                group_response = SupplierGroupResponse.from_orm_obj(obj.group)
            data = {
                "id": obj.id,
                "identification": obj.identification,
                "client_type": obj.client_type,
                "full_name": obj.full_name,
                "business_name": obj.business_name,
                "address": obj.address,
                "phone": obj.phone,
                "email": obj.email,
                "tax_address": obj.tax_address,
                "tax_phone": obj.tax_phone,
                "tax_email": obj.tax_email,
                "is_taxpayer": obj.is_taxpayer,
                "retention_types": obj.retention_types if obj.retention_types else [],
                "is_active": obj.is_active,
                "notes": obj.notes,
                "group_id": obj.group_id,
                "group": group_response,
                "created_at": obj.created_at,
                "updated_at": obj.updated_at,
            }
            return super().model_validate(data, *args, **kwargs)
        return super().model_validate(obj, *args, **kwargs)


class SupplierSearch(BaseModel):
    search: Optional[str] = None
    client_type: Optional[ClientType] = None
    is_taxpayer: Optional[bool] = None
    is_active: Optional[bool] = None
    group_id: Optional[int] = None
