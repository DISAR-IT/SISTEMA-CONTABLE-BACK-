from pydantic import BaseModel, Field, model_validator
from typing import Optional, Any
from datetime import datetime
import enum


class CategoryEstado(str, enum.Enum):
    activo = "activo"
    inactivo = "inactivo"


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    cash: bool = False
    estado: CategoryEstado = CategoryEstado.activo
    account_id: Optional[int] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    cash: Optional[bool] = None
    estado: Optional[CategoryEstado] = None
    account_id: Optional[int] = None


class CategorySearch(BaseModel):
    search: Optional[str] = None
    estado: Optional[CategoryEstado] = None
    cash: Optional[bool] = None


class CategoryResponse(BaseModel):
    id: int
    name: str
    cash: bool
    estado: CategoryEstado
    account_id: Optional[int] = None
    account_code: Optional[str] = None
    account_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_orm(cls, obj: Any) -> "CategoryResponse":
        # Custom validator/mapper logic to flatten account
        # Since pydantic v2 from_attributes can be tricky with properties on model that don't exist
        # We use a similar approach to PaymentFormResponse if we can import Any/model_validator
        # But this file didn't have those imports. I need to add them.
        pass

    # Using the same pattern as PaymentFormResponse
    @model_validator(mode="before")
    @classmethod
    def flatten_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return cls.ORMProxy(data)
        return data

    class ORMProxy:
        def __init__(self, obj):
            self._obj = obj

        def __getattr__(self, name):
            if name == "account_code":
                return (
                    self._obj.account.code
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )
            if name == "account_name":
                return (
                    self._obj.account.name
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )
            return getattr(self._obj, name)
