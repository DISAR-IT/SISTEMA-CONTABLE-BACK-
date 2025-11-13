from pydantic import BaseModel, Field
from typing import Optional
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


class CreditTypeCreate(CreditTypeBase):
    pass


class CreditTypeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    cuotas: Optional[int] = Field(None, ge=0)
    aplica_compra: Optional[bool] = None
    aplica_venta: Optional[bool] = None
    estado: Optional[CreditTypeEstado] = None
    orden: Optional[int] = Field(None, ge=0)


class CreditTypeResponse(BaseModel):
    id: int
    name: str
    cuotas: int
    aplica_compra: bool
    aplica_venta: bool
    estado: CreditTypeEstado
    orden: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


