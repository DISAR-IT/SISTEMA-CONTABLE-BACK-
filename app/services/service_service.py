from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.service import Service, ServiceCategory
from app.models.ice_item import ICEItem
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceSearch
from app.schemas.common import PaginationParams


class ServiceService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_service_by_id(self, service_id: int, company_id: int) -> Optional[Service]:
        """Obtener servicio por ID y empresa"""
        from app.models.price_type import ServicePrice
        result = await self.db.execute(
            select(Service)
            .options(
                selectinload(Service.prices).selectinload(ServicePrice.price_type)
            )
            .where(Service.id == service_id, Service.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_service_by_code(self, code: str, company_id: int) -> Optional[Service]:
        """Obtener servicio por código y empresa"""
        result = await self.db.execute(
            select(Service).where(Service.code == code, Service.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_services(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ServiceSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Service], int]:
        """Obtener lista de servicios con paginación filtrados por empresa"""
        from app.models.price_type import ServicePrice
        query = select(Service).options(
            selectinload(Service.prices).selectinload(ServicePrice.price_type)
        ).where(Service.company_id == company_id)

        if point_emission_id:
            query = query.where(Service.point_emission_id == point_emission_id)
        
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
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        services = result.scalars().all()
        
        return services, total
    
    async def create_service(self, service_data: ServiceCreate, company_id: int, point_emission_id: Optional[int] = None) -> Service:
        """Crear nuevo servicio"""
        # Verificar código único en la empresa
        existing_service = await self.get_service_by_code(service_data.code, company_id)
        if existing_service:
            raise ConflictException("El código ya está registrado en esta empresa")
        
        # Validar ice_item_id si viene provisto
        if getattr(service_data, 'ice_item_id', None) is not None:
            result = await self.db.execute(select(ICEItem).where(ICEItem.id == service_data.ice_item_id))
            ice_item = result.scalar_one_or_none()
            if not ice_item:
                raise NotFoundException("ICE Item no encontrado")
        
        # Crear servicio
        service_data_dict = service_data.dict()
        service_data_dict['company_id'] = company_id
        service_data_dict['point_emission_id'] = point_emission_id
        service = Service(**service_data_dict)
        
        self.db.add(service)
        await self.db.commit()
        
        # Obtener el servicio creado con sus relaciones
        created_service = await self.get_service_by_id(service.id, company_id)
        return created_service
    
    async def update_service(self, service_id: int, service_data: ServiceUpdate, company_id: int) -> Service:
        """Actualizar servicio"""
        service = await self.get_service_by_id(service_id, company_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        # Verificar código único si se está actualizando
        if service_data.code and service_data.code != service.code:
            existing_service = await self.get_service_by_code(service_data.code, company_id)
            if existing_service:
                raise ConflictException("El código ya está registrado en esta empresa")
        
        # Actualizar campos
        update_data = service_data.dict(exclude_unset=True)

        # Validar ice_item_id si viene provisto en la actualización
        if 'ice_item_id' in update_data and update_data['ice_item_id'] is not None:
            result = await self.db.execute(select(ICEItem).where(ICEItem.id == update_data['ice_item_id']))
            ice_item = result.scalar_one_or_none()
            if not ice_item:
                raise NotFoundException("ICE Item no encontrado")
        if update_data:
            await self.db.execute(
                update(Service)
                .where(Service.id == service_id, Service.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(service)
        
        return service
    
    async def delete_service(self, service_id: int, company_id: int) -> bool:
        """Eliminar servicio permanentemente"""
        service = await self.get_service_by_id(service_id, company_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        # Eliminar servicio permanentemente
        await self.db.execute(
            delete(Service)
            .where(Service.id == service_id, Service.company_id == company_id)
        )
        await self.db.commit()
        
        return True
    
    async def deactivate_service(self, service_id: int, company_id: int) -> Service:
        """Desactivar servicio"""
        service = await self.get_service_by_id(service_id, company_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        await self.db.execute(
            update(Service)
            .where(Service.id == service_id, Service.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(service)
        
        return service
    
    async def activate_service(self, service_id: int, company_id: int) -> Service:
        """Activar servicio"""
        service = await self.get_service_by_id(service_id, company_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        await self.db.execute(
            update(Service)
            .where(Service.id == service_id, Service.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(service)
        
        return service
