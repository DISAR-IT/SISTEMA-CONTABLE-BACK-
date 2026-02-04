from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date

from app.api.deps import get_current_active_user, get_db, get_company_context, get_optional_establishment_context
from app.models.user import User
from app.services.downloadable_service import DownloadableService
from app.schemas.downloadable import DownloadableType, DownloadableSearch
from app.schemas.common import ListResponse, PaginationParams
from app.core.exceptions import ValidationException

router = APIRouter()


@router.get("/", response_model=ListResponse)
async def get_downloadables(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    document_type: DownloadableType = Query(..., description="Tipo de documento (invoices, credit_notes, retentions, purchases, referral_guides, sales_notes)"),
    date_from: Optional[date] = Query(None, description="Fecha inicial (fecha de emisión)"),
    date_to: Optional[date] = Query(None, description="Fecha final (fecha de emisión)"),
    search: Optional[str] = Query(None, description="Búsqueda por número de documento o notas"),
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Obtener documentos descargables según el tipo especificado.
    
    Soporta los siguientes tipos de documentos:
    - **invoices**: Facturas
    - **credit_notes**: Notas de Crédito
    - **retentions**: Retenciones
    - **purchases**: Compras
    - **referral_guides**: Guías de Remisión
    - **sales_notes**: Notas de Venta
    
    Permite filtrar por:
    - Rango de fechas de emisión
    - Búsqueda de texto en número de documento o notas
    - Paginación estándar
    """
    # Validar fechas
    if date_from and date_to and date_from > date_to:
        raise ValidationException("La fecha inicial no puede ser mayor que la fecha final")
    
    # Crear parámetros de búsqueda
    search_params = DownloadableSearch(
        document_type=document_type,
        date_from=date_from,
        date_to=date_to,
        search=search
    )
    
    # Crear parámetros de paginación
    pagination = PaginationParams(
        page=page,
        size=size
    )
    
    # Obtener documentos
    service = DownloadableService(db)
    try:
        documents, total = await service.get_downloadables(
            company_id=company_id,
            pagination=pagination,
            search_params=search_params,
            point_emission_id=emission_point_id
        )
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al obtener documentos: {str(e)}"
        )
    
    # Calcular número de páginas
    pages = (total + size - 1) // size if total > 0 else 0
    
    return ListResponse(
        success=True,
        message=f"Se encontraron {total} documentos de tipo {document_type.value}",
        data=documents,
        total=total,
        page=page,
        size=size,
        pages=pages
    )
