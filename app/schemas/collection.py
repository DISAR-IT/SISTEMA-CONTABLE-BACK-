from pydantic import BaseModel
from typing import List
from decimal import Decimal


class CategorySummary(BaseModel):
    """Resumen de categoría con total adeudado"""
    category_id: int
    category_name: str
    total: Decimal
    client_count: int

    class Config:
        from_attributes = True


class CollectionResponse(BaseModel):
    """Respuesta del servicio de collections"""
    lines: List[str]
    categories: List[CategorySummary]
    # Información de paginación solo para lines
    total_lines: int
    page: int
    size: int
    pages: int

    class Config:
        from_attributes = True

