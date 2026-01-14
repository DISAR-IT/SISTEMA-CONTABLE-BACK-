from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.api.deps import get_current_active_user, get_db, get_company_context, get_optional_establishment_context
from app.schemas.product_cut import ProductCutCreate, ProductCutResponse, ProductCutUpdate, ProductCutSearch
from app.schemas.common import PaginationParams, DataResponse, ListResponse, ResponseBase
from app.services.product_cut_service import ProductCutService
from app.models.product import ProductCutStatus
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=ListResponse[ProductCutResponse])
async def get_product_cuts(
    pagination: PaginationParams = Depends(),
    search_params: ProductCutSearch = Depends(),
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de cortes de producto con filtros avanzados"""
    service = ProductCutService(db)
    cuts, total = await service.get_product_cuts(
        company_id=company_id,
        pagination=pagination,
        search_params=search_params,
        point_emission_id=point_emission_id
    )
    
    pages = (total + pagination.size - 1) // pagination.size
    
    return ListResponse(
        data=cuts,
        total=total,
        page=pagination.page,
        size=pagination.size,
        pages=pages,
        message="Lista de cortes de producto obtenida"
    )


@router.get("/{cut_id}", response_model=DataResponse[ProductCutResponse])
async def get_product_cut(
    cut_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener un corte de producto por ID"""
    service = ProductCutService(db)
    cut = await service.get_product_cut(cut_id, company_id)
    return DataResponse(data=cut, message="Corte de producto obtenido")


@router.post("/", response_model=DataResponse[ProductCutResponse])
async def create_product_cut(
    cut_data: ProductCutCreate,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo corte de producto"""
    service = ProductCutService(db)
    cut = await service.create_product_cut(
        cut_data=cut_data,
        company_id=company_id,
        user_id=current_user.id,
        point_emission_id=point_emission_id
    )
    return DataResponse(data=cut, message="Corte de producto creado exitosamente")


@router.post("/{cut_id}/authorize", response_model=DataResponse[ProductCutResponse])
async def authorize_product_cut(
    cut_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Autorizar un corte de producto"""
    service = ProductCutService(db)
    cut = await service.authorize_product_cut(
        cut_id=cut_id,
        company_id=company_id,
        user_id=current_user.id
    )
    return DataResponse(data=cut, message="Corte de producto autorizado y stock actualizado")


@router.post("/{cut_id}/cancel", response_model=DataResponse[ProductCutResponse])
async def cancel_product_cut(
    cut_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Cancelar un corte de producto"""
    service = ProductCutService(db)
    cut = await service.cancel_product_cut(cut_id, company_id)
    return DataResponse(data=cut, message="Corte de producto cancelado")


@router.put("/{cut_id}", response_model=DataResponse[ProductCutResponse])
async def update_product_cut(
    cut_id: int,
    cut_data: ProductCutUpdate,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar un corte de producto"""
    service = ProductCutService(db)
    cut = await service.update_product_cut(
        cut_id=cut_id,
        cut_data=cut_data,
        company_id=company_id
    )
    return DataResponse(data=cut, message="Corte de producto actualizado")


@router.delete("/{cut_id}", response_model=ResponseBase)
async def delete_product_cut(
    cut_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar un corte de producto"""
    service = ProductCutService(db)
    await service.delete_product_cut(cut_id, company_id)
    return ResponseBase(message="Corte de producto eliminado correctamente")
