from fastapi import APIRouter, Depends, HTTPException, status, Query, Path
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.api.deps import get_current_active_user, get_db, require_admin, get_optional_establishment_context, get_company_context
from app.core.database import get_db
from app.schemas.audit_log import AuditLogResponse, AuditLogSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("/", response_model=ListResponse[AuditLogResponse])
async def get_audit_logs(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    table_name: Optional[str] = Query(None, description="Filtrar por nombre de tabla (ej: clients, invoices)"),
    record_id: Optional[str] = Query(None, description="Filtrar por ID del registro"),
    user_id: Optional[int] = Query(None, description="Filtrar por ID del usuario"),
    action: Optional[str] = Query(None, description="Filtrar por acción: CREATE, UPDATE, DELETE"),
    start_date: Optional[datetime] = Query(None, description="Fecha de inicio para filtrar"),
    end_date: Optional[datetime] = Query(None, description="Fecha de fin para filtrar"),
    current_user: User = Depends(require_admin),  # Solo admins pueden ver logs de auditoría
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de logs de auditoría con filtros opcionales"""
    pagination = PaginationParams(page=page, size=size)
    
    # Crear parámetros de búsqueda si hay filtros
    search_params = None
    if any([table_name, record_id, user_id, action, start_date, end_date]):
        search_params = AuditLogSearch(
            table_name=table_name,
            record_id=record_id,
            user_id=user_id,
            action=action,
            start_date=start_date,
            end_date=end_date
        )
    
    audit_service = AuditService(db)
    logs, total = await audit_service.get_audit_logs(company_id, pagination, search_params, emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de logs de auditoría obtenida"
    )


@router.get("/tables", response_model=ListResponse[str])
async def get_audit_tables(
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de todas las tablas que tienen logs de auditoría"""
    audit_service = AuditService(db)
    tables = await audit_service.get_tables_with_audit_logs(company_id)
    
    return ListResponse(
        data=tables,
        total=len(tables),
        page=1,
        size=len(tables),
        pages=1,
        message="Lista de tablas con logs de auditoría obtenida"
    )


@router.get("/by-table/{table_name}", response_model=ListResponse[AuditLogResponse])
async def get_audit_logs_by_table(
    table_name: str = Path(..., description="Nombre de la tabla (ej: clients, invoices, products)"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    action: Optional[str] = Query(None, description="Filtrar por acción: CREATE, UPDATE, DELETE"),
    user_id: Optional[int] = Query(None, description="Filtrar por ID del usuario"),
    start_date: Optional[datetime] = Query(None, description="Fecha de inicio para filtrar"),
    end_date: Optional[datetime] = Query(None, description="Fecha de fin para filtrar"),
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener logs de auditoría filtrados por tabla específica (ej: clients, invoices, products)"""
    pagination = PaginationParams(page=page, size=size)
    
    search_params = None
    if any([action, user_id, start_date, end_date]):
        search_params = AuditLogSearch(
            action=action,
            user_id=user_id,
            start_date=start_date,
            end_date=end_date
        )
    
    audit_service = AuditService(db)
    logs, total = await audit_service.get_logs_by_table(company_id, table_name, pagination, search_params, emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message=f"Lista de logs de auditoría para tabla '{table_name}' obtenida"
    )


@router.get("/by-table/{table_name}/records/{record_id}", response_model=ListResponse[AuditLogResponse])
async def get_audit_logs_by_record(
    table_name: str = Path(..., description="Nombre de la tabla (ej: clients, invoices, products)"),
    record_id: str = Path(..., description="ID del registro específico"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(100, ge=1, le=500, description="Tamaño de página (máximo 500 para historial completo)"),
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener todos los logs de auditoría de un registro específico (ej: todos los cambios de un cliente con ID X)"""
    pagination = PaginationParams(page=page, size=size)
    
    audit_service = AuditService(db)
    logs, total = await audit_service.get_logs_by_record(company_id, table_name, record_id, pagination, emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message=f"Historial completo de cambios para {table_name} con ID {record_id}"
    )


@router.get("/{log_id}", response_model=DataResponse[AuditLogResponse])
async def get_audit_log(
    log_id: int = Path(..., description="ID del log de auditoría"),
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener un log de auditoría específico por ID"""
    audit_service = AuditService(db)
    log = await audit_service.get_audit_log_by_id(log_id, company_id)
    
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Log de auditoría no encontrado"
        )
    
    return DataResponse(
        data=AuditLogResponse.model_validate(log),
        message="Log de auditoría obtenido"
    )


@router.delete("/{log_id}", response_model=DataResponse[dict])
async def delete_audit_log(
    log_id: int = Path(..., description="ID del log de auditoría a eliminar"),
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar un log de auditoría específico por ID"""
    audit_service = AuditService(db)
    deleted = await audit_service.delete_audit_log(log_id, company_id, emission_point_id)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Log de auditoría no encontrado o no tienes permisos para eliminarlo"
        )
    
    return DataResponse(
        data={"deleted_id": log_id},
        message="Log de auditoría eliminado exitosamente"
    )


@router.delete("/", response_model=DataResponse[dict])
async def delete_audit_logs(
    table_name: Optional[str] = Query(None, description="Eliminar logs de una tabla específica"),
    record_id: Optional[str] = Query(None, description="Eliminar logs de un registro específico"),
    user_id: Optional[int] = Query(None, description="Eliminar logs de un usuario específico"),
    action: Optional[str] = Query(None, description="Eliminar logs por acción: CREATE, UPDATE, DELETE"),
    start_date: Optional[datetime] = Query(None, description="Eliminar logs desde esta fecha"),
    end_date: Optional[datetime] = Query(None, description="Eliminar logs hasta esta fecha"),
    current_user: User = Depends(require_admin),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Eliminar logs de auditoría masivamente según filtros.
    
    ⚠️ ADVERTENCIA: Esta operación es irreversible. 
    Se requiere al menos un filtro para evitar eliminaciones accidentales.
    """
    # Validar que haya al menos un filtro (por seguridad)
    if not any([table_name, record_id, user_id, action, start_date, end_date]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Se requiere al menos un filtro para eliminar logs. Esto previene eliminaciones accidentales."
        )
    
    search_params = AuditLogSearch(
        table_name=table_name,
        record_id=record_id,
        user_id=user_id,
        action=action,
        start_date=start_date,
        end_date=end_date
    )
    
    audit_service = AuditService(db)
    deleted_count = await audit_service.delete_audit_logs_by_filters(company_id, search_params, emission_point_id)
    
    return DataResponse(
        data={"deleted_count": deleted_count},
        message=f"Se eliminaron {deleted_count} log(s) de auditoría"
    )

