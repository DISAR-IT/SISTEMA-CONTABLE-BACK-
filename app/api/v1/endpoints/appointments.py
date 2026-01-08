from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date

from app.api.deps import get_db, get_company_context, get_establishment_context, get_optional_establishment_context, require_roles_or_permission
from app.core.database import get_db
from app.schemas.appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentResponse, AppointmentSearch,
    AppointmentListResponse, AppointmentDataResponse
)
from app.schemas.common import PaginationParams
from app.schemas.response_models import DR, LR
from app.models.user import User, UserRole
from app.models.appointment import AppointmentStatus, BookingSource
from app.services.appointment_service import AppointmentService

router = APIRouter()


def _enrich_appointment_response(appointment) -> dict:
    """Enriquecer respuesta de cita con nombres de entidades relacionadas"""
    response_data = {
        "id": appointment.id,
        "company_id": appointment.company_id,
        "client_id": appointment.client_id,
        "service_id": appointment.service_id,
        "vehicle_id": appointment.vehicle_id,
        "date": appointment.date,
        "start_time": appointment.start_time,
        "end_time": appointment.end_time,
        "duration_minutes": appointment.duration_minutes,
        "status": appointment.status,
        "notes": appointment.notes,
        "booking_link": appointment.booking_link,
        "booking_source": appointment.booking_source,
        "confirmation_sent": appointment.confirmation_sent,
        "reminder_sent": appointment.reminder_sent,
        "created_by": appointment.created_by,
        "created_at": appointment.created_at,
        "updated_at": appointment.updated_at,
    }
    
    # Agregar información del cliente si está disponible
    if appointment.client:
        response_data["client_name"] = appointment.client.display_name
        # Obtener email y teléfono del cliente (pueden estar en campos legacy o en JSON)
        if appointment.client.email:
            response_data["client_email"] = appointment.client.email
        elif appointment.client.emails and appointment.client.primary_email_index is not None:
            try:
                response_data["client_email"] = appointment.client.emails[appointment.client.primary_email_index]
            except (IndexError, TypeError):
                pass
        
        if appointment.client.phone:
            response_data["client_phone"] = appointment.client.phone
        elif appointment.client.phones and appointment.client.primary_phone_index is not None:
            try:
                response_data["client_phone"] = appointment.client.phones[appointment.client.primary_phone_index]
            except (IndexError, TypeError):
                pass
    
    # Agregar información del servicio si está disponible
    if appointment.service:
        response_data["service_name"] = appointment.service.name
    
    # Agregar información del vehículo si está disponible
    if appointment.vehicle:
        response_data["vehicle_info"] = appointment.vehicle.display_name
    
    return response_data


@router.get("/", response_model=AppointmentListResponse)
async def get_appointments(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    date_from: Optional[date] = Query(None, description="Filtro por fecha (desde)"),
    date_to: Optional[date] = Query(None, description="Filtro por fecha (hasta)"),
    status: Optional[str] = Query(None, description="Filtro por estado"),
    client_id: Optional[int] = Query(None, description="Filtro por ID de cliente"),
    service_id: Optional[int] = Query(None, description="Filtro por ID de servicio"),
    vehicle_id: Optional[int] = Query(None, description="Filtro por ID de vehículo"),
    booking_source: Optional[str] = Query(None, description="Filtro por origen de reserva"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de citas de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size)
    
    # Construir parámetros de búsqueda
    search_params = None
    if any([date_from, date_to, status, client_id, service_id, vehicle_id, booking_source]):
        status_enum = None
        if status:
            try:
                status_enum = AppointmentStatus(status)
            except ValueError:
                pass
        
        booking_source_enum = None
        if booking_source:
            try:
                booking_source_enum = BookingSource(booking_source)
            except ValueError:
                pass
        
        search_params = AppointmentSearch(
            date_from=date_from,
            date_to=date_to,
            status=status_enum,
            client_id=client_id,
            service_id=service_id,
            vehicle_id=vehicle_id,
            booking_source=booking_source_enum
        )
    
    appointment_service = AppointmentService(db)
    appointments, total = await appointment_service.get_appointments(
        company_id,
        pagination,
        search_params,
        point_emission_id=emission_point_id
    )
    
    pages = (total + size - 1) // size
    
    # Enriquecer respuestas
    enriched_data = [_enrich_appointment_response(apt) for apt in appointments]
    
    return AppointmentListResponse(
        data=[AppointmentResponse(**data) for data in enriched_data],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Citas recuperadas exitosamente"
    )


@router.get("/booking/{booking_link}", response_model=AppointmentDataResponse)
async def get_appointment_by_booking_link(
    booking_link: str,
    db: AsyncSession = Depends(get_db)
):
    """Obtener cita por booking_link (para enlaces públicos)"""
    appointment_service = AppointmentService(db)
    appointment = await appointment_service.get_appointment_by_booking_link(booking_link)
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada"
        )
    
    enriched_data = _enrich_appointment_response(appointment)
    
    return AppointmentDataResponse(
        data=AppointmentResponse(**enriched_data),
        message="Cita recuperada exitosamente"
    )


@router.get("/{appointment_id}", response_model=AppointmentDataResponse)
async def get_appointment(
    appointment_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener cita por ID de la empresa del usuario"""
    appointment_service = AppointmentService(db)
    appointment = await appointment_service.get_appointment_by_id(appointment_id, company_id)
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cita no encontrada"
        )
    
    enriched_data = _enrich_appointment_response(appointment)
    
    return AppointmentDataResponse(
        data=AppointmentResponse(**enriched_data),
        message="Cita recuperada exitosamente"
    )


@router.post("/", response_model=AppointmentDataResponse)
async def create_appointment(
    appointment_data: AppointmentCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva cita en la empresa del usuario"""
    appointment_service = AppointmentService(db)
    appointment = await appointment_service.create_appointment(
        appointment_data, 
        company_id, 
        created_by=current_user.id,
        point_emission_id=emission_point_id
    )
    
    enriched_data = _enrich_appointment_response(appointment)
    
    return AppointmentDataResponse(
        data=AppointmentResponse(**enriched_data),
        message="Cita creada exitosamente"
    )


@router.put("/{appointment_id}", response_model=AppointmentDataResponse)
async def update_appointment(
    appointment_id: int,
    appointment_data: AppointmentUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar cita de la empresa del usuario"""
    appointment_service = AppointmentService(db)
    appointment = await appointment_service.update_appointment(appointment_id, appointment_data, company_id)
    
    enriched_data = _enrich_appointment_response(appointment)
    
    return AppointmentDataResponse(
        data=AppointmentResponse(**enriched_data),
        message="Cita actualizada exitosamente"
    )


@router.delete("/{appointment_id}", response_model=AppointmentDataResponse)
async def delete_appointment(
    appointment_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar cita permanentemente de la empresa del usuario"""
    appointment_service = AppointmentService(db)
    await appointment_service.delete_appointment(appointment_id, company_id)
    
    return AppointmentDataResponse(
        data=None,
        message="Cita eliminada exitosamente"
    )
