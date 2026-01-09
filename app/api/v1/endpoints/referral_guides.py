from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date

from app.api.deps import get_db, get_current_active_user, get_company_context, get_establishment_context, get_optional_establishment_context
from app.models.user import User
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.schemas.referral_guide import (
    ReferralGuideCreate,
    ReferralGuideUpdate,
    ReferralGuideResponse,
    ReferralGuideSearch,
    ReferralGuideStatus,
    ReferralGuideSriStatus
)
from app.services.referral_guide_service import ReferralGuideService

router = APIRouter()

@router.post("/", response_model=DataResponse[ReferralGuideResponse])
async def create_referral_guide(
    data: ReferralGuideCreate,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    establishment_id: int = Depends(get_establishment_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva guía de remisión"""
    try:
        service = ReferralGuideService(db)
        guide = await service.create_referral_guide(data, company_id, current_user.id, establishment_id, emission_point_id)
        return DataResponse(
            data=ReferralGuideResponse.model_validate(guide, from_attributes=True),
            message="Guía de remisión creada exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get("/", response_model=ListResponse[ReferralGuideResponse])
async def get_referral_guides(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    guide_status: Optional[ReferralGuideStatus] = Query(None, alias="status"),
    sri_status: Optional[ReferralGuideSriStatus] = None,
    warehouse_origin_id: Optional[int] = None,
    warehouse_destination_id: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Listar guías de remisión"""
    service = ReferralGuideService(db)
    pagination = PaginationParams(page=page, size=size)
    search_params = ReferralGuideSearch(
        search=search,
        start_date=start_date,
        end_date=end_date,
        status=guide_status,
        sri_status=sri_status,
        warehouse_origin_id=warehouse_origin_id,
        warehouse_destination_id=warehouse_destination_id
    )
    
    guides, total = await service.get_referral_guides(company_id, pagination, search_params, point_emission_id=emission_point_id)
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[ReferralGuideResponse.model_validate(g, from_attributes=True) for g in guides],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Listado de guías de remisión"
    )

@router.get("/{guide_id}", response_model=DataResponse[ReferralGuideResponse])
async def get_referral_guide(
    guide_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener detalle de guía de remisión"""
    service = ReferralGuideService(db)
    guide = await service.get_referral_guide_by_id(guide_id, company_id)
    if not guide:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guía no encontrada")
        
    return DataResponse(
        data=ReferralGuideResponse.model_validate(guide, from_attributes=True),
        message="Detalle de guía de remisión"
    )

@router.put("/{guide_id}", response_model=DataResponse[ReferralGuideResponse])
async def update_referral_guide(
    guide_id: int,
    data: ReferralGuideUpdate,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar guía de remisión"""
    try:
        service = ReferralGuideService(db)
        guide = await service.update_referral_guide(guide_id, data, company_id)
        return DataResponse(
            data=ReferralGuideResponse.model_validate(guide, from_attributes=True),
            message="Guía actualizada exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        # Log error
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.delete("/{guide_id}")
async def delete_referral_guide(
    guide_id: int,
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar guía de remisión"""
    try:
        service = ReferralGuideService(db)
        await service.delete_referral_guide(guide_id, company_id)
        return DataResponse(data=None, message="Guía eliminada exitosamente")
    except NotFoundException as e:
         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
         raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
