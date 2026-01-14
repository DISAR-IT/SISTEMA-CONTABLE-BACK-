from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.api import deps
from app.core.database import get_db
from app.schemas.product_cut import ProductCutCreate, ProductCutResponse, ProductCutUpdate
from app.schemas.common import PaginationParams
from app.services.product_cut_service import ProductCutService
from app.models.product import ProductCutStatus

router = APIRouter()


@router.get("/", response_model=List[ProductCutResponse])
async def get_product_cuts(
    request: Request,
    pagination: PaginationParams = Depends(),
    status: Optional[ProductCutStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de cortes de producto"""
    service = ProductCutService(db)
    cuts, total = await service.get_product_cuts(
        company_id=request.state.company_id,
        pagination=pagination,
        status=status
    )
    request.state.total_count = total
    return cuts


@router.get("/{cut_id}", response_model=ProductCutResponse)
async def get_product_cut(
    cut_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Obtener un corte de producto por ID"""
    service = ProductCutService(db)
    return await service.get_product_cut(cut_id, request.state.company_id)


@router.post("/", response_model=ProductCutResponse)
async def create_product_cut(
    cut_data: ProductCutCreate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo corte de producto"""
    service = ProductCutService(db)
    return await service.create_product_cut(
        cut_data=cut_data,
        company_id=request.state.company_id,
        user_id=request.state.user_id,
        point_emission_id=getattr(request.state, "point_emission_id", None)
    )


@router.post("/{cut_id}/authorize", response_model=ProductCutResponse)
async def authorize_product_cut(
    cut_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Autorizar un corte de producto"""
    service = ProductCutService(db)
    return await service.authorize_product_cut(
        cut_id=cut_id,
        company_id=request.state.company_id,
        user_id=request.state.user_id
    )


@router.post("/{cut_id}/cancel", response_model=ProductCutResponse)
async def cancel_product_cut(
    cut_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Cancelar un corte de producto"""
    service = ProductCutService(db)
    return await service.cancel_product_cut(cut_id, request.state.company_id)


@router.put("/{cut_id}", response_model=ProductCutResponse)
async def update_product_cut(
    cut_id: int,
    cut_data: ProductCutUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Actualizar un corte de producto"""
    service = ProductCutService(db)
    return await service.update_product_cut(
        cut_id=cut_id,
        cut_data=cut_data,
        company_id=request.state.company_id
    )


@router.delete("/{cut_id}")
async def delete_product_cut(
    cut_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Eliminar un corte de producto"""
    service = ProductCutService(db)
    await service.delete_product_cut(cut_id, request.state.company_id)
    return {"message": "Corte de producto eliminado correctamente"}
