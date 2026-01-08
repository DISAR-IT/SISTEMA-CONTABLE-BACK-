from pydantic import BaseModel, Field
from typing import Generic, TypeVar, Optional, List
from datetime import datetime

T = TypeVar('T')


class ResponseBase(BaseModel):
    """Esquema base para respuestas"""
    success: bool = True
    message: str = "Operación exitosa"


class DataResponse(ResponseBase, Generic[T]):
    """Esquema para respuestas con datos"""
    data: Optional[T] = None


class ListResponse(ResponseBase, Generic[T]):
    """Esquema para respuestas con listas"""
    data: List[T]
    total: int
    page: int
    size: int
    pages: int


class PaginationParams(BaseModel):
    """Parámetros de paginación"""
    page: int = Field(1, ge=1, description="Número de página")
    size: int = Field(10, ge=1, le=5000, description="Tamaño de página")
    search: Optional[str] = Field(None, description="Término de búsqueda")


class TimestampMixin(BaseModel):
    """Mixin para campos de timestamp"""
    created_at: datetime
    updated_at: Optional[datetime] = None


class IDMixin(BaseModel):
    """Mixin para campo ID"""
    id: int


class BaseSchema(BaseModel):
    """Esquema base con configuración común"""
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
