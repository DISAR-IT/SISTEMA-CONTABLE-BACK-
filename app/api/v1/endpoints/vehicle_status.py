from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_roles_or_permission
from app.core.database import get_db
from app.schemas.vehicle_status import (
    VehicleSearchRequest,
    VehicleStatusResponse,
    VehicleStatusHistoryResponse,
    WorkOrderDetail,
    VehicleInfo,
    MileageHistoryItem,
    OilChangeReminderResponse
)
from app.schemas.common import DataResponse, ListResponse
from app.models.user import User, UserRole
from app.services.vehicle_status_service import VehicleStatusService

router = APIRouter()


def _format_vehicle_status_response(vehicle) -> dict:
    """Format vehicle status response"""
    response = {
        "id": vehicle.id,
        "client_id": vehicle.client_id,
        "license_plate": vehicle.license_plate,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "year": vehicle.manufacturing_year,
        "color": vehicle.color,
        "status": "active" if vehicle.is_active else "inactive",
    }
    
    # Add client info if available
    if vehicle.client:
        response["client_name"] = vehicle.client.display_name
        response["client_identification"] = vehicle.client.identification
    
    # Add last service date if available
    if hasattr(vehicle, '_last_service_date'):
        response["last_service_date"] = vehicle._last_service_date
    
    return response


def _format_work_order_detail(work_order) -> dict:
    """Format work order detail for history"""
    # Calculate duration display
    duration_display = work_order.get_duration_display()
    duration_hours = duration_display["total_hours"] if duration_display else None
    duration_days = duration_display["days"] if duration_display else None
    duration_display_str = duration_display["display"] if duration_display else None
    
    detail = {
        "id": work_order.id,
        "work_order_number": work_order.work_order_number,
        "start_time": work_order.start_time,
        "end_time": work_order.end_time,
        "duration_minutes": work_order.duration_minutes,
        "duration_hours": duration_hours,
        "duration_days": duration_days,
        "duration_display": duration_display_str,
        "status": work_order.status,
        "technician_id": work_order.technician_id,
        "mileage_at_service": work_order.mileage_at_service,
        "technical_notes": work_order.technical_notes,
        "total_products": work_order.total_products,
        "total_services": work_order.total_services,
        "total_amount": work_order.total_amount,
        "created_at": work_order.created_at,
        "items": []
    }
    
    # Add technician name if available
    if work_order.technician:
        detail["technician_name"] = work_order.technician.full_name
    
    # Add items
    if hasattr(work_order, 'items') and work_order.items:
        detail["items"] = [
            {
                "id": item.id,
                "product_id": item.product_id,
                "service_id": item.service_id,
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal,
                "total_amount": item.total_amount,
                "code": item.code,
            }
            for item in work_order.items
        ]
    
    return detail


@router.post("/search", response_model=ListResponse[VehicleStatusResponse])
async def search_vehicles(
    search_request: VehicleSearchRequest,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Search vehicles by client or license plate"""
    vehicle_status_service = VehicleStatusService(db)
    
    if search_request.search_type == "client":
        if not search_request.client_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="client_id is required when search_type is 'client'"
            )
        vehicles = await vehicle_status_service.search_vehicles_by_client(
            search_request.client_id,
            company_id
        )
    elif search_request.search_type == "plate":
        if not search_request.license_plate:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="license_plate is required when search_type is 'plate'"
            )
        vehicle = await vehicle_status_service.search_vehicle_by_plate(
            search_request.license_plate,
            company_id
        )
        vehicles = [vehicle] if vehicle else []
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="search_type must be 'client' or 'plate'"
        )
    
    formatted_vehicles = [_format_vehicle_status_response(v) for v in vehicles]
    
    return ListResponse(
        data=[VehicleStatusResponse(**v) for v in formatted_vehicles],
        total=len(formatted_vehicles),
        page=1,
        size=len(formatted_vehicles),
        pages=1,
        message="Vehicles found"
    )


@router.get("/{vehicle_id}/history", response_model=DataResponse[VehicleStatusHistoryResponse])
async def get_vehicle_status_history(
    vehicle_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get complete vehicle status history with all work orders"""
    vehicle_status_service = VehicleStatusService(db)
    history_data = await vehicle_status_service.get_vehicle_status_history(vehicle_id, company_id)
    
    if not history_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found"
        )
    
    vehicle = history_data["vehicle"]
    work_orders = history_data["work_orders"]
    
    # Format vehicle info
    vehicle_info = {
        "id": vehicle.id,
        "client_id": vehicle.client_id,
        "license_plate": vehicle.license_plate,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "year": vehicle.manufacturing_year,
        "color": vehicle.color,
        "current_mileage": history_data.get("current_mileage"),
        "status": "active" if vehicle.is_active else "inactive",
    }
    
    if vehicle.client:
        vehicle_info["client_name"] = vehicle.client.display_name
        vehicle_info["client_identification"] = vehicle.client.identification
    
    # Format work orders
    work_order_details = [_format_work_order_detail(wo) for wo in work_orders]
    
    # Format oil change reminders
    reminders = history_data.get("oil_change_reminders", [])
    reminder_details = [
        {
            "id": r.id,
            "vehicle_id": r.vehicle_id,
            "work_order_id": r.work_order_id,
            "reminder_date": r.reminder_date,
            "mileage_at_service": r.mileage_at_service,
            "estimated_next_mileage": r.estimated_next_mileage,
            "oil_change_mileage_interval": r.oil_change_mileage_interval,
            "is_notified": r.is_notified,
            "status": r.status,
            "created_at": r.created_at,
            "updated_at": r.updated_at,
        }
        for r in reminders
    ]
    
    # Format mileage history
    mileage_history = history_data.get("mileage_history", [])
    mileage_history_details = [
        {
            "work_order_id": mh["work_order_id"],
            "work_order_number": mh["work_order_number"],
            "service_date": mh["service_date"],
            "mileage": mh["mileage"],
            "mileage_difference": mh["mileage_difference"],
            "service_description": mh.get("service_description"),
        }
        for mh in mileage_history
    ]
    
    # Build response
    response_data = {
        "vehicle": vehicle_info,
        "work_orders": work_order_details,
        "oil_change_reminders": reminder_details,
        "mileage_history": mileage_history_details,
        "total_services": history_data["total_services"],
        "total_amount": history_data["total_amount"],
        "last_service_date": history_data["last_service_date"],
    }
    
    return DataResponse(
        data=VehicleStatusHistoryResponse(**response_data),
        message="Vehicle status history retrieved successfully"
    )
