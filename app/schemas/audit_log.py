from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from app.schemas.common import BaseSchema


class AuditLogResponse(BaseSchema):
    """Esquema de respuesta para log de auditoría"""
    id: int
    company_id: Optional[int] = None
    point_emission_id: Optional[int] = None
    user_id: Optional[int] = None
    action: str  # CREATE, UPDATE, DELETE
    table_name: str
    record_id: str
    old_values: Optional[Dict[str, Any]] = None
    new_values: Optional[Dict[str, Any]] = None
    timestamp: datetime


class AuditLogSearch(BaseModel):
    """Parámetros de búsqueda para logs de auditoría"""
    company_id: Optional[int] = Field(None, description="Filtrar por ID de empresa")
    point_emission_id: Optional[int] = Field(None, description="Filtrar por ID de punto de emisión")
    table_name: Optional[str] = Field(None, description="Nombre de la tabla a filtrar (ej: clients, invoices)")
    record_id: Optional[str] = Field(None, description="ID del registro específico")
    user_id: Optional[int] = Field(None, description="ID del usuario que realizó la acción")
    action: Optional[str] = Field(None, description="Tipo de acción: CREATE, UPDATE, DELETE")
    start_date: Optional[datetime] = Field(None, description="Fecha de inicio para filtrar")
    end_date: Optional[datetime] = Field(None, description="Fecha de fin para filtrar")

