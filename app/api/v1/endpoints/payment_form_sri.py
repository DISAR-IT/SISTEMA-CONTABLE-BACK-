from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_roles_or_permission
from app.schemas.payment_form_sri import PaymentFormSRIResponse, PaymentFormSRISearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.payment_form_sri_service import PaymentFormSRIService

router = APIRouter()


@router.get("/", response_model=ListResponse[PaymentFormSRIResponse])
async def list_payment_form_sri(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    is_active: Optional[bool] = Query(None, description="Filtrar por activo"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = PaymentFormSRISearch(search=search, is_active=is_active)
    service = PaymentFormSRIService(db)
    items, total = await service.get_list(pagination, search_params)
    pages = (total + size - 1) // size
    return ListResponse(
        data=[PaymentFormSRIResponse.model_validate(x) for x in items],
        total=total, page=page, size=size, pages=pages,
        message="Lista de formas de pago SRI obtenida"
    )


