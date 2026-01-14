from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, delete
from datetime import datetime

from app.models.audit_log import AuditLog
from app.schemas.audit_log import AuditLogSearch
from app.schemas.common import PaginationParams


class AuditService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_audit_logs(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[AuditLogSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[AuditLog], int]:
        """Obtener logs de auditoría con paginación y filtros"""
        query = select(AuditLog).where(AuditLog.company_id == company_id)
        
        # Aplicar filtros
        if search_params:
            conditions = []
            
            if search_params.table_name:
                conditions.append(AuditLog.table_name == search_params.table_name)
            
            if search_params.record_id:
                conditions.append(AuditLog.record_id == str(search_params.record_id))
            
            if search_params.user_id:
                conditions.append(AuditLog.user_id == search_params.user_id)
            
            if search_params.action:
                conditions.append(AuditLog.action == search_params.action.upper())
            
            if search_params.start_date:
                conditions.append(AuditLog.timestamp >= search_params.start_date)
            
            if search_params.end_date:
                conditions.append(AuditLog.timestamp <= search_params.end_date)
            
            if hasattr(search_params, "point_emission_id") and search_params.point_emission_id:
                conditions.append(AuditLog.point_emission_id == search_params.point_emission_id)
            
            if conditions:
                query = query.where(and_(*conditions))
        
        # Filtrar por punto de emisión si se proporciona
        if point_emission_id:
            query = query.where(AuditLog.point_emission_id == point_emission_id)
        
        # Contar total antes de aplicar paginación y ordenamiento
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Ordenar por timestamp descendente (más recientes primero)
        query = query.order_by(AuditLog.timestamp.desc())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        logs = result.scalars().all()
        
        return logs, total
    
    async def get_logs_by_table(
        self,
        company_id: int,
        table_name: str,
        pagination: PaginationParams,
        search_params: Optional[AuditLogSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[AuditLog], int]:
        """Obtener logs de auditoría filtrados por tabla específica"""
        search = search_params or AuditLogSearch()
        search.table_name = table_name
        return await self.get_audit_logs(company_id, pagination, search, point_emission_id)
    
    async def get_logs_by_record(
        self,
        company_id: int,
        table_name: str,
        record_id: str,
        pagination: Optional[PaginationParams] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[AuditLog], int]:
        """Obtener todos los logs de auditoría de un registro específico"""
        pagination = pagination or PaginationParams(page=1, size=100)
        search = AuditLogSearch(table_name=table_name, record_id=record_id)
        return await self.get_audit_logs(company_id, pagination, search, point_emission_id)
    
    async def get_audit_log_by_id(self, log_id: int, company_id: int) -> Optional[AuditLog]:
        """Obtener un log de auditoría por ID asegurando pertenencia a la empresa"""
        result = await self.db.execute(
            select(AuditLog).where(AuditLog.id == log_id, AuditLog.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_tables_with_audit_logs(self, company_id: int) -> List[str]:
        """Obtener lista de todas las tablas que tienen logs de auditoría para la empresa"""
        query = select(AuditLog.table_name).where(AuditLog.company_id == company_id).distinct().order_by(AuditLog.table_name)
        result = await self.db.execute(query)
        return [row[0] for row in result.all()]
    
    async def delete_audit_log(self, log_id: int, company_id: int, point_emission_id: Optional[int] = None) -> bool:
        """Eliminar un log de auditoría por ID"""
        # Primero verificar que existe y pertenece a la empresa
        log = await self.get_audit_log_by_id(log_id, company_id)
        if not log:
            return False
        
        # Verificar filtrado por punto de emisión si aplica
        if point_emission_id and log.point_emission_id != point_emission_id:
            return False
        
        # Eliminar el log
        await self.db.delete(log)
        await self.db.commit()
        return True
    
    async def delete_audit_logs_by_filters(
        self,
        company_id: int,
        search_params: Optional[AuditLogSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> int:
        """Eliminar logs de auditoría según filtros para una empresa. Retorna la cantidad de logs eliminados"""
        # Construir condiciones de eliminación con company_id obligatorio
        conditions = [AuditLog.company_id == company_id]
        
        if search_params:
            if search_params.table_name:
                conditions.append(AuditLog.table_name == search_params.table_name)
            
            if search_params.record_id:
                conditions.append(AuditLog.record_id == str(search_params.record_id))
            
            if search_params.user_id:
                conditions.append(AuditLog.user_id == search_params.user_id)
            
            if search_params.action:
                conditions.append(AuditLog.action == search_params.action.upper())
            
            if search_params.start_date:
                conditions.append(AuditLog.timestamp >= search_params.start_date)
            
            if search_params.end_date:
                conditions.append(AuditLog.timestamp <= search_params.end_date)
        
        # Filtrar por punto de emisión si se proporciona
        if point_emission_id:
            conditions.append(AuditLog.point_emission_id == point_emission_id)
        
        # Construir query de eliminación
        delete_query = delete(AuditLog).where(and_(*conditions))
        
        # Ejecutar eliminación
        result = await self.db.execute(delete_query)
        await self.db.commit()
        
        return result.rowcount

