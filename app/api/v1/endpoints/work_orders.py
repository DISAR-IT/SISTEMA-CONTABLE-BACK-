from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.api.deps import get_db, get_company_context, get_establishment_context, get_optional_establishment_context, require_roles_or_permission
from app.core.database import get_db
from app.schemas.work_order import (
    WorkOrderCreate, WorkOrderUpdate, WorkOrderResponse, WorkOrderSearch
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.work_order_service import WorkOrderService

router = APIRouter()


def _enrich_work_order_response(work_order) -> dict:
    """Enrich work order response with related entity names"""
    # Calculate duration display
    duration_display = work_order.get_duration_display()
    duration_hours = duration_display["total_hours"] if duration_display else None
    duration_days = duration_display["days"] if duration_display else None
    duration_display_str = duration_display["display"] if duration_display else None
    
    response_data = {
        "id": work_order.id,
        "company_id": work_order.company_id,
        "work_order_number": work_order.work_order_number,
        "client_id": work_order.client_id,
        "vehicle_id": work_order.vehicle_id,
        "technician_id": work_order.technician_id,
        "start_time": work_order.start_time,
        "end_time": work_order.end_time,
        "duration_minutes": work_order.duration_minutes,
        "duration_hours": duration_hours,
        "duration_days": duration_days,
        "duration_display": duration_display_str,
        "status": work_order.status,
        "mileage_at_service": work_order.mileage_at_service,
        "total_products": work_order.total_products,
        "total_services": work_order.total_services,
        "total_amount": work_order.total_amount,
        "notes": work_order.notes,
        "technical_notes": work_order.technical_notes,
        "evidences": work_order.evidences,
        "created_at": work_order.created_at,
        "updated_at": work_order.updated_at,
    }
    
    # Add client name if available
    if work_order.client:
        response_data["client_name"] = work_order.client.display_name
    
    # Add vehicle info if available
    if work_order.vehicle:
        response_data["vehicle_plate"] = work_order.vehicle.license_plate
        response_data["vehicle_brand"] = work_order.vehicle.brand
        response_data["vehicle_model"] = work_order.vehicle.model
    
    # Add technician name if available
    if work_order.technician:
        response_data["technician_name"] = work_order.technician.full_name
    
    # Add items (ensure items are loaded)
    response_data["items"] = []
    if hasattr(work_order, 'items') and work_order.items is not None:
        response_data["items"] = [
            {
                "id": item.id,
                "work_order_id": item.work_order_id,
                "product_id": item.product_id,
                "service_id": item.service_id,
                "warehouse_id": item.warehouse_id,
                "description": item.description,
                "code": item.code,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal,
                "total_amount": item.total_amount,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            for item in work_order.items
        ]
    
    return response_data


@router.get("/", response_model=ListResponse[WorkOrderResponse])
async def get_work_orders(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term"),
    client_id: Optional[int] = Query(None, description="Filter by client ID"),
    vehicle_id: Optional[int] = Query(None, description="Filter by vehicle ID"),
    technician_id: Optional[int] = Query(None, description="Filter by technician ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    start_date: Optional[datetime] = Query(None, description="Filter by start date (from)"),
    end_date: Optional[datetime] = Query(None, description="Filter by start date (to)"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Get list of work orders from the user's company"""
    pagination = PaginationParams(page=page, size=size, search=search)
    
    # Build search params
    search_params = None
    if any([search, client_id, vehicle_id, technician_id, status, start_date, end_date]):
        from app.models.work_order import WorkOrderStatus
        status_enum = None
        if status:
            try:
                status_enum = WorkOrderStatus(status)
            except ValueError:
                pass
        
        search_params = WorkOrderSearch(
            search=search,
            client_id=client_id,
            vehicle_id=vehicle_id,
            technician_id=technician_id,
            status=status_enum,
            start_date=start_date,
            end_date=end_date
        )
    
    work_order_service = WorkOrderService(db)
    work_orders, total = await work_order_service.get_work_orders(
        company_id,
        pagination,
        search_params,
        point_emission_id=emission_point_id
    )
    
    pages = (total + size - 1) // size
    
    # Enrich responses
    enriched_data = [_enrich_work_order_response(wo) for wo in work_orders]
    
    return ListResponse(
        data=[WorkOrderResponse(**data) for data in enriched_data],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Work orders list retrieved"
    )


@router.get("/{work_order_id}", response_model=DataResponse[WorkOrderResponse])
async def get_work_order(
    work_order_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get work order by ID from the user's company"""
    work_order_service = WorkOrderService(db)
    work_order = await work_order_service.get_work_order_by_id(work_order_id, company_id)
    
    if not work_order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work order not found"
        )
    
    enriched_data = _enrich_work_order_response(work_order)
    
    return DataResponse(
        data=WorkOrderResponse(**enriched_data),
        message="Work order retrieved"
    )


@router.post("/", response_model=DataResponse[WorkOrderResponse])
async def create_work_order(
    work_order_data: WorkOrderCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Create new work order in the user's company"""
    work_order_service = WorkOrderService(db)
    work_order = await work_order_service.create_work_order(work_order_data, company_id, point_emission_id=emission_point_id)
    
    enriched_data = _enrich_work_order_response(work_order)
    
    return DataResponse(
        data=WorkOrderResponse(**enriched_data),
        message="Work order created successfully"
    )


@router.put("/{work_order_id}", response_model=DataResponse[WorkOrderResponse])
async def update_work_order(
    work_order_id: int,
    work_order_data: WorkOrderUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Update work order from the user's company"""
    work_order_service = WorkOrderService(db)
    work_order = await work_order_service.update_work_order(work_order_id, work_order_data, company_id)
    
    enriched_data = _enrich_work_order_response(work_order)
    
    return DataResponse(
        data=WorkOrderResponse(**enriched_data),
        message="Work order updated successfully"
    )


@router.delete("/{work_order_id}")
async def delete_work_order(
    work_order_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Delete work order permanently from the user's company"""
    work_order_service = WorkOrderService(db)
    await work_order_service.delete_work_order(work_order_id, company_id)
    
    return DataResponse(
        data=None,
        message="Work order deleted successfully"
    )
