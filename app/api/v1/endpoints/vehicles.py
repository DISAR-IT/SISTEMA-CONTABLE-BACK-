from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_roles_or_permission
from app.core.database import get_db
from app.schemas.vehicle import VehicleCreate, VehicleUpdate, VehicleResponse, VehicleSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.vehicle_service import VehicleService

router = APIRouter()


@router.get("/", response_model=ListResponse[VehicleResponse])
async def get_vehicles(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    client_id: Optional[int] = Query(None, description="Filter by client ID"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get list of vehicles from the user's company"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = VehicleSearch(
        search=search,
        client_id=client_id
    ) if search or client_id else None
    
    vehicle_service = VehicleService(db)
    vehicles, total = await vehicle_service.get_vehicles(
        company_id,
        pagination,
        search_params,
        client_id=client_id
    )
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[VehicleResponse.model_validate(vehicle) for vehicle in vehicles],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Vehicle list retrieved"
    )


@router.get("/{vehicle_id}", response_model=DataResponse[VehicleResponse])
async def get_vehicle(
    vehicle_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get vehicle by ID from the user's company"""
    vehicle_service = VehicleService(db)
    vehicle = await vehicle_service.get_vehicle_by_id(vehicle_id, company_id)
    
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found"
        )
    
    return DataResponse(
        data=VehicleResponse.model_validate(vehicle),
        message="Vehicle retrieved"
    )


@router.post("/", response_model=DataResponse[VehicleResponse])
async def create_vehicle(
    vehicle_data: VehicleCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Create new vehicle in the user's company"""
    vehicle_service = VehicleService(db)
    vehicle = await vehicle_service.create_vehicle(vehicle_data, company_id)
    
    return DataResponse(
        data=VehicleResponse.model_validate(vehicle),
        message="Vehicle created successfully"
    )


@router.put("/{vehicle_id}", response_model=DataResponse[VehicleResponse])
async def update_vehicle(
    vehicle_id: int,
    vehicle_data: VehicleUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Update vehicle from the user's company"""
    vehicle_service = VehicleService(db)
    vehicle = await vehicle_service.update_vehicle(vehicle_id, vehicle_data, company_id)
    
    return DataResponse(
        data=VehicleResponse.model_validate(vehicle),
        message="Vehicle updated successfully"
    )


@router.delete("/{vehicle_id}")
async def delete_vehicle(
    vehicle_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Delete vehicle permanently from the user's company"""
    vehicle_service = VehicleService(db)
    await vehicle_service.delete_vehicle(vehicle_id, company_id)
    
    return DataResponse(
        data=None,
        message="Vehicle deleted successfully"
    )


@router.patch("/{vehicle_id}/deactivate", response_model=DataResponse[VehicleResponse])
async def deactivate_vehicle(
    vehicle_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Deactivate vehicle from the user's company"""
    vehicle_service = VehicleService(db)
    vehicle = await vehicle_service.deactivate_vehicle(vehicle_id, company_id)
    
    return DataResponse(
        data=VehicleResponse.model_validate(vehicle),
        message="Vehicle deactivated successfully"
    )


@router.patch("/{vehicle_id}/activate", response_model=DataResponse[VehicleResponse])
async def activate_vehicle(
    vehicle_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activate vehicle from the user's company"""
    vehicle_service = VehicleService(db)
    vehicle = await vehicle_service.activate_vehicle(vehicle_id, company_id)
    
    return DataResponse(
        data=VehicleResponse.model_validate(vehicle),
        message="Vehicle activated successfully"
    )
