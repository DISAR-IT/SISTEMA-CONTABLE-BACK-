from pydantic import BaseModel, Field, model_validator
from typing import Optional, Any
from datetime import datetime
import enum


class CreditTypeEstado(str, enum.Enum):
    activo = "activo"
    inactivo = "inactivo"


class CreditTypeBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    cuotas: int = Field(0, ge=0)
    aplica_compra: bool = False
    aplica_venta: bool = True
    estado: CreditTypeEstado = CreditTypeEstado.activo
    orden: int = Field(0, ge=0)
    sell_account_id: Optional[int] = None
    buy_account_id: Optional[int] = None


class CreditTypeCreate(CreditTypeBase):
    pass


class CreditTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    cuotas: Optional[int] = Field(None, ge=0)
    aplica_compra: Optional[bool] = None
    aplica_venta: Optional[bool] = None
    estado: Optional[CreditTypeEstado] = None
    orden: Optional[int] = Field(None, ge=0)
    sell_account_id: Optional[int] = None
    buy_account_id: Optional[int] = None


class CreditTypeResponse(BaseModel):
    id: int
    name: str
    cuotas: int
    aplica_compra: bool
    aplica_venta: bool
    estado: CreditTypeEstado
    orden: int
    sell_account_id: Optional[int] = None
    sell_account_code: Optional[str] = None
    sell_account_name: Optional[str] = None
    buy_account_id: Optional[int] = None
    buy_account_code: Optional[str] = None
    buy_account_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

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
            # Interceptar sell_account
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

            # Interceptar buy_account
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

            return getattr(self._obj, name)
