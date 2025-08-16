from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.service import Service, ServiceCategory
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceSearch
from app.schemas.common import PaginationParams


class ServiceService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_service_by_id(self, service_id: int) -> Optional[Service]:
        """Obtener servicio por ID"""
        result = await self.db.execute(
            select(Service).where(Service.id == service_id)
        )
        return result.scalar_one_or_none()
    
    async def get_service_by_code(self, code: str) -> Optional[Service]:
        """Obtener servicio por código"""
        result = await self.db.execute(
            select(Service).where(Service.code == code)
        )
        return result.scalar_one_or_none()
    
    async def get_services(
        self, 
        pagination: PaginationParams,
        search_params: Optional[ServiceSearch] = None
    ) -> tuple[List[Service], int]:
        """Obtener lista de servicios con paginación"""
        query = select(Service)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Service.name.ilike(search_term)) |
                    (Service.code.ilike(search_term)) |
                    (Service.description.ilike(search_term))
                )
            if search_params.category:
                query = query.where(Service.category == search_params.category)
            if search_params.is_active is not None:
                query = query.where(Service.is_active == search_params.is_active)
        
        # Contar total
        count_query = select(Service.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        services = result.scalars().all()
        
        return services, total
    
    async def create_service(self, service_data: ServiceCreate) -> Service:
        """Crear nuevo servicio"""
        # Verificar código único
        existing_service = await self.get_service_by_code(service_data.code)
        if existing_service:
            raise ConflictException("El código ya está registrado")
        
        # Crear servicio
        service = Service(**service_data.dict())
        
        self.db.add(service)
        await self.db.commit()
        await self.db.refresh(service)
        
        return service
    
    async def update_service(self, service_id: int, service_data: ServiceUpdate) -> Service:
        """Actualizar servicio"""
        service = await self.get_service_by_id(service_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        # Verificar código único si se está actualizando
        if service_data.code and service_data.code != service.code:
            existing_service = await self.get_service_by_code(service_data.code)
            if existing_service:
                raise ConflictException("El código ya está registrado")
        
        # Actualizar campos
        update_data = service_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Service)
                .where(Service.id == service_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(service)
        
        return service
    
    async def delete_service(self, service_id: int) -> bool:
        """Eliminar servicio (desactivar)"""
        service = await self.get_service_by_id(service_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        # Desactivar servicio en lugar de eliminarlo
        await self.db.execute(
            update(Service)
            .where(Service.id == service_id)
            .values(is_active=False)
        )
        await self.db.commit()
        
        return True
    
    async def activate_service(self, service_id: int) -> Service:
        """Activar servicio"""
        service = await self.get_service_by_id(service_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        await self.db.execute(
            update(Service)
            .where(Service.id == service_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(service)
        
        return service
