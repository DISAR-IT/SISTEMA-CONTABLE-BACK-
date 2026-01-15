from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import enum


class CategoryEstado(str, enum.Enum):
    activo = "activo"
    inactivo = "inactivo"


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    cash: bool = False
    estado: CategoryEstado = CategoryEstado.activo


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    cash: Optional[bool] = None
    estado: Optional[CategoryEstado] = None


class CategorySearch(BaseModel):
    search: Optional[str] = None
    estado: Optional[CategoryEstado] = None
    cash: Optional[bool] = None


class CategoryResponse(BaseModel):
    id: int
    name: str
    cash: bool
    estado: CategoryEstado
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


