from pydantic import BaseModel, Field, model_validator
from typing import Optional, Any
from datetime import datetime


class PaymentFormBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    sell_account_id: Optional[int] = None
    buy_account_id: Optional[int] = None
    apply_sell: bool
    apply_get: bool
    is_active: bool = True


class PaymentFormCreate(PaymentFormBase):
    pass


class PaymentFormUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=30)
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    sell_account_id: Optional[int] = None
    buy_account_id: Optional[int] = None
    apply_sell: Optional[bool] = None
    apply_get: Optional[bool] = None
    is_active: Optional[bool] = None


class PaymentFormResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None

    sell_account_id: Optional[int] = None
    sell_account_name: Optional[str] = None
    sell_account_code: Optional[str] = None

    buy_account_id: Optional[int] = None
    buy_account_name: Optional[str] = None
    buy_account_code: Optional[str] = None

    payment_form_sri_name: Optional[str] = None
    apply_sell: bool
    apply_get: bool
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @model_validator(mode="before")
    @classmethod
    def flatten_fields(cls, data: Any) -> Any:
        # Si es un objeto (ORM), usamos un proxy para interceptar los campos
        if not isinstance(data, dict):
            return cls.ORMProxy(data)
        return data

    class ORMProxy:
        def __init__(self, obj):
            self._obj = obj

        def __getattr__(self, name):
            # Interceptar sell_account_code / name
            if name == "sell_account_code":
                return (
                    self._obj.sell_account.code
                    if hasattr(self._obj, "sell_account") and self._obj.sell_account
                    else None
                )
            if name == "sell_account_name":
                return (
                    self._obj.sell_account.name
                    if hasattr(self._obj, "sell_account") and self._obj.sell_account
                    else None
                )

            # Interceptar buy_account_code / name
            if name == "buy_account_code":
                return (
                    self._obj.buy_account.code
                    if hasattr(self._obj, "buy_account") and self._obj.buy_account
                    else None
                )
            if name == "buy_account_name":
                return (
                    self._obj.buy_account.name
                    if hasattr(self._obj, "buy_account") and self._obj.buy_account
                    else None
                )

            # Interceptar payment_form_sri_name si no existe en el modelo
            if name == "payment_form_sri_name":
                return (
                    self._obj.payment_form_sri.name
                    if hasattr(self._obj, "payment_form_sri")
                    and self._obj.payment_form_sri
                    else None
                )

            return getattr(self._obj, name)


class PaymentFormSearch(BaseModel):
    search: Optional[str] = None
    is_active: Optional[bool] = None
