from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date
from typing import List, Optional

from app.api.deps import get_db, require_admin_or_vendedor, get_company_context
from app.models.user import User
from app.schemas.common import DataResponse
from app.schemas.collection import CollectionResponse, CategorySummary
from app.services.collection_service import CollectionService


router = APIRouter()


@router.get("/", response_model=DataResponse[CollectionResponse])
async def get_collections(
    bank_id: str = Query(..., description="Bank ID"),
    fecha_desde: date = Query(..., description="Start date (YYYY-MM-DD)"),
    fecha_hasta: date = Query(..., description="End date (YYYY-MM-DD)"),
    category_id: Optional[int] = Query(None, description="Filtrar por categoría de cliente"),
    page: int = Query(1, ge=1, description="Número de página (solo para lines)"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página (solo para lines)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Get collection lines in file format for interbank collections.
    Supports different banks: Pacifico, Banecuador, Guayaquil, Pichincha.
    Each bank has its own specific format.
    Also returns categories summary with totals per category.
    
    Note: Las categories siempre se retornan completas sin paginar.
    Solo las lines se paginan según los parámetros page y size.
    
    Si se especifica category_id, solo se incluirán líneas de clientes de esa categoría.
    """
    service = CollectionService(db)
    result = await service.get_collections(
        bank_id=bank_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        company_id=company_id,
        category_id=category_id
    )
    
    # Convertir las categorías a CategorySummary (siempre todas, sin paginar)
    categories = [
        CategorySummary(
            category_id=cat["category_id"],
            category_name=cat["category_name"],
            total=cat["total"],
            client_count=cat["client_count"]
        )
        for cat in result["categories"]
    ]
    
    # Paginar solo las lines
    all_lines = result["lines"]
    total_lines = len(all_lines)
    pages = (total_lines + size - 1) // size if total_lines > 0 else 0
    
    # Calcular índices para la paginación
    start_idx = (page - 1) * size
    end_idx = start_idx + size
    paginated_lines = all_lines[start_idx:end_idx]
    
    collection_response = CollectionResponse(
        lines=paginated_lines,
        categories=categories,
        total_lines=total_lines,
        page=page,
        size=size,
        pages=pages
    )
    
    return DataResponse(
        data=collection_response,
        message="Collections generated successfully" if result["lines"] else "No collections found for the specified bank"
    )

