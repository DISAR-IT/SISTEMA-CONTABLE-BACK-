from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, get_establishment_context, get_optional_establishment_context, require_roles_or_permission
from app.schemas.payment_form import PaymentFormCreate, PaymentFormUpdate, PaymentFormResponse, PaymentFormSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.payment_form_service import PaymentFormService

router = APIRouter()


@router.get("/", response_model=ListResponse[PaymentFormResponse])
async def get_payment_forms(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    is_active: Optional[bool] = Query(None, description="Filtrar por activo"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de formas de pago de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = PaymentFormSearch(search=search, is_active=is_active)
    
    service = PaymentFormService(db)
    items, total = await service.get_payment_forms(company_id, pagination, search_params, emission_point_id)
    pages = (total + size - 1) // size
    
    # Construir respuestas con el nombre del SRI
    responses = []
    for item in items:
        response_data = PaymentFormResponse.model_validate(item)
        if item.payment_form_sri:
            response_data.payment_form_sri_name = item.payment_form_sri.name
        responses.append(response_data)
    
    return ListResponse(
        data=responses,
        total=total, page=page, size=size, pages=pages,
        message="Lista de formas de pago obtenida"
    )


@router.get("/{payment_form_id}", response_model=DataResponse[PaymentFormResponse])
async def get_payment_form(
    payment_form_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener forma de pago por ID de la empresa del usuario"""
    service = PaymentFormService(db)
    obj = await service.get_payment_form_by_id(payment_form_id, company_id)
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forma de pago no encontrada")
    
    # Construir respuesta con el nombre del SRI
    response_data = PaymentFormResponse.model_validate(obj)
    if obj.payment_form_sri:
        response_data.payment_form_sri_name = obj.payment_form_sri.name
    
    return DataResponse(data=response_data, message="Forma de pago obtenida")


@router.post("/", response_model=DataResponse[PaymentFormResponse])
async def create_payment_form(
    payload: PaymentFormCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva forma de pago en la empresa del usuario"""
    service = PaymentFormService(db)
    obj = await service.create_payment_form(payload, company_id, emission_point_id)
    return DataResponse(data=PaymentFormResponse.model_validate(obj), message="Forma de pago creada")


@router.put("/{payment_form_id}", response_model=DataResponse[PaymentFormResponse])
async def update_payment_form(
    payment_form_id: int,
    payload: PaymentFormUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar forma de pago de la empresa del usuario"""
    service = PaymentFormService(db)
    obj = await service.update_payment_form(payment_form_id, company_id, payload)
    return DataResponse(data=PaymentFormResponse.model_validate(obj), message="Forma de pago actualizada")


@router.delete("/{payment_form_id}")
async def delete_payment_form(
    payment_form_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar forma de pago permanentemente de la empresa del usuario"""
    service = PaymentFormService(db)
    await service.delete_payment_form(payment_form_id, company_id)
    return DataResponse(data=None, message="Forma de pago eliminada")


@router.patch("/{payment_form_id}/deactivate", response_model=DataResponse[PaymentFormResponse])
async def deactivate_payment_form(
    payment_form_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar forma de pago de la empresa del usuario"""
    service = PaymentFormService(db)
    obj = await service.deactivate_payment_form(payment_form_id, company_id)
    return DataResponse(data=PaymentFormResponse.model_validate(obj), message="Forma de pago desactivada")


@router.patch("/{payment_form_id}/activate", response_model=DataResponse[PaymentFormResponse])
async def activate_payment_form(
    payment_form_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar forma de pago de la empresa del usuario"""
    service = PaymentFormService(db)
    obj = await service.activate_payment_form(payment_form_id, company_id)
    return DataResponse(data=PaymentFormResponse.model_validate(obj), message="Forma de pago activada")


