from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.client import Client, ClientType
from app.models.credit_type import CreditType
from app.models.vehicle import Vehicle
from app.models.oil_change_reminder import OilChangeReminder
from app.models.work_order import WorkOrder, WorkOrderItem
from app.schemas.client import ClientCreate, ClientUpdate, ClientSearch
from app.schemas.common import PaginationParams


class ClientService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_client_by_id(self, client_id: int, company_id: int) -> Optional[Client]:
        """Obtener cliente por ID y empresa"""
        result = await self.db.execute(
            select(Client).where(Client.id == client_id, Client.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_client_by_identification(self, identification: str, company_id: int) -> Optional[Client]:
        """Obtener cliente por identificación y empresa"""
        result = await self.db.execute(
            select(Client).where(Client.identification == identification, Client.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_clients(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ClientSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Client], int]:
        """Obtener lista de clientes con paginación filtrados por empresa"""
        query = select(Client).where(Client.company_id == company_id)
        
        if point_emission_id:
            query = query.where(Client.point_emission_id == point_emission_id)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Client.full_name.ilike(search_term)) |
                    (Client.business_name.ilike(search_term)) |
                    (Client.identification.ilike(search_term))
                )
            if search_params.client_type:
                query = query.where(Client.client_type == search_params.client_type)
            if search_params.is_taxpayer is not None:
                query = query.where(Client.is_taxpayer == search_params.is_taxpayer)
            if search_params.is_active is not None:
                query = query.where(Client.is_active == search_params.is_active)
        
        # Contar total
        count_query = select(Client.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        clients = result.scalars().all()
        
        return clients, total
    
    async def create_client(self, client_data: ClientCreate, company_id: int, point_emission_id: Optional[int] = None) -> Client:
        """Crear nuevo cliente"""
        # Verificar identificación única en la empresa
        existing_client = await self.get_client_by_identification(client_data.identification, company_id)
        if existing_client:
            raise ConflictException("La identificación ya está registrada en esta empresa")
        
        # Validar tipo de crédito si se envía
        if getattr(client_data, "credit_type_id", None) is not None:
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == client_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")
        
        # Crear cliente
        client_data_dict = client_data.dict()
        client_data_dict['company_id'] = company_id
        if point_emission_id:
            client_data_dict['point_emission_id'] = point_emission_id
        client = Client(**client_data_dict)
        
        self.db.add(client)
        await self.db.commit()
        await self.db.refresh(client)
        
        return client
    
    async def update_client(self, client_id: int, client_data: ClientUpdate, company_id: int) -> Client:
        """Actualizar cliente"""
        client = await self.get_client_by_id(client_id, company_id)
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        # Verificar identificación única si se está actualizando
        if client_data.identification and client_data.identification != client.identification:
            existing_client = await self.get_client_by_identification(client_data.identification, company_id)
            if existing_client:
                raise ConflictException("La identificación ya está registrada en esta empresa")
        
        # Validar tipo de crédito si se envía
        if getattr(client_data, "credit_type_id", None) is not None and client_data.credit_type_id != getattr(client, "credit_type_id", None):
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == client_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")

        # Actualizar campos
        update_data = client_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Client)
                .where(Client.id == client_id, Client.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(client)
        
        return client
    
    async def delete_client(self, client_id: int, company_id: int) -> bool:
        """Eliminar cliente permanentemente"""
        client = await self.get_client_by_id(client_id, company_id)
        if not client:
            raise NotFoundException("Cliente no encontrado")

        # Eliminar vehículos del cliente (y dependencias) antes de borrar el cliente
        vehicle_ids = (await self.db.execute(
            select(Vehicle.id).where(Vehicle.company_id == company_id, Vehicle.client_id == client_id)
        )).scalars().all()

        if vehicle_ids:
            # Borrar recordatorios asociados a esos vehículos
            await self.db.execute(
                delete(OilChangeReminder).where(
                    OilChangeReminder.company_id == company_id,
                    OilChangeReminder.vehicle_id.in_(vehicle_ids),
                )
            )

            # Borrar órdenes de trabajo asociadas a esos vehículos (primero items)
            work_order_ids = (await self.db.execute(
                select(WorkOrder.id).where(
                    WorkOrder.company_id == company_id,
                    WorkOrder.vehicle_id.in_(vehicle_ids),
                )
            )).scalars().all()

            if work_order_ids:
                await self.db.execute(
                    delete(WorkOrderItem).where(WorkOrderItem.work_order_id.in_(work_order_ids))
                )
                await self.db.execute(
                    delete(WorkOrder).where(WorkOrder.id.in_(work_order_ids))
                )

            # Finalmente borrar los vehículos
            await self.db.execute(
                delete(Vehicle).where(Vehicle.id.in_(vehicle_ids))
            )

        # Eliminar cliente permanentemente
        await self.db.execute(
            delete(Client).where(Client.id == client_id, Client.company_id == company_id)
        )
        await self.db.commit()
        
        return True
    
    async def deactivate_client(self, client_id: int, company_id: int) -> Client:
        """Desactivar cliente"""
        client = await self.get_client_by_id(client_id, company_id)
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        await self.db.execute(
            update(Client)
            .where(Client.id == client_id, Client.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(client)
        
        return client
    
    async def activate_client(self, client_id: int, company_id: int) -> Client:
        """Activar cliente"""
        client = await self.get_client_by_id(client_id, company_id)
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        await self.db.execute(
            update(Client)
            .where(Client.id == client_id, Client.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(client)
        
        return client
