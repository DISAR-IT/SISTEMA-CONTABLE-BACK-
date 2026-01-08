from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.vehicle import Vehicle
from app.models.client import Client
from app.schemas.vehicle import VehicleCreate, VehicleUpdate, VehicleSearch
from app.schemas.common import PaginationParams


class VehicleService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_vehicle_by_id(self, vehicle_id: int, company_id: int) -> Optional[Vehicle]:
        """Get vehicle by ID and company"""
        result = await self.db.execute(
            select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_vehicle_by_license_plate(self, license_plate: str, company_id: int) -> Optional[Vehicle]:
        """Get vehicle by license plate and company"""
        result = await self.db.execute(
            select(Vehicle).where(
                Vehicle.license_plate == license_plate,
                Vehicle.company_id == company_id
            )
        )
        return result.scalar_one_or_none()
    
    async def get_vehicles(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[VehicleSearch] = None,
        client_id: Optional[int] = None
    ) -> tuple[List[Vehicle], int]:
        """Get list of vehicles with pagination filtered by company"""
        query = select(Vehicle).where(Vehicle.company_id == company_id)
        
        # Filter by client if provided
        if client_id:
            query = query.where(Vehicle.client_id == client_id)
        
        # Apply filters
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Vehicle.license_plate.ilike(search_term)) |
                    (Vehicle.brand.ilike(search_term)) |
                    (Vehicle.model.ilike(search_term))
                )
            if search_params.client_id:
                query = query.where(Vehicle.client_id == search_params.client_id)
            if search_params.vehicle_type:
                query = query.where(Vehicle.vehicle_type == search_params.vehicle_type)
            if search_params.fuel_type:
                query = query.where(Vehicle.fuel_type == search_params.fuel_type)
            if search_params.is_active is not None:
                query = query.where(Vehicle.is_active == search_params.is_active)
        
        # Count total
        count_query = select(Vehicle.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Apply pagination
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        vehicles = result.scalars().all()
        
        return vehicles, total
    
    async def create_vehicle(self, vehicle_data: VehicleCreate, company_id: int) -> Vehicle:
        """Create new vehicle"""
        # Verify client exists and belongs to company
        client = (await self.db.execute(
            select(Client).where(Client.id == vehicle_data.client_id, Client.company_id == company_id)
        )).scalar_one_or_none()
        
        if not client:
            raise NotFoundException("Client not found")
        
        # Verify license plate is unique in the company
        existing_vehicle = await self.get_vehicle_by_license_plate(vehicle_data.license_plate, company_id)
        if existing_vehicle:
            raise ConflictException("License plate already registered in this company")
        
        # Create vehicle
        vehicle_data_dict = vehicle_data.dict()
        vehicle_data_dict['company_id'] = company_id
        vehicle = Vehicle(**vehicle_data_dict)
        
        self.db.add(vehicle)
        await self.db.commit()
        await self.db.refresh(vehicle)
        
        return vehicle
    
    async def update_vehicle(self, vehicle_id: int, vehicle_data: VehicleUpdate, company_id: int) -> Vehicle:
        """Update vehicle"""
        vehicle = await self.get_vehicle_by_id(vehicle_id, company_id)
        if not vehicle:
            raise NotFoundException("Vehicle not found")
        
        # Verify license plate is unique if being updated
        if vehicle_data.license_plate and vehicle_data.license_plate != vehicle.license_plate:
            existing_vehicle = await self.get_vehicle_by_license_plate(vehicle_data.license_plate, company_id)
            if existing_vehicle:
                raise ConflictException("License plate already registered in this company")
        
        # Update fields
        update_data = vehicle_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Vehicle)
                .where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(vehicle)
        
        return vehicle
    
    async def delete_vehicle(self, vehicle_id: int, company_id: int) -> bool:
        """Delete vehicle permanently"""
        vehicle = await self.get_vehicle_by_id(vehicle_id, company_id)
        if not vehicle:
            raise NotFoundException("Vehicle not found")
        
        # Delete vehicle permanently
        await self.db.execute(
            delete(Vehicle)
            .where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
        )
        await self.db.commit()
        
        return True
    
    async def deactivate_vehicle(self, vehicle_id: int, company_id: int) -> Vehicle:
        """Deactivate vehicle"""
        vehicle = await self.get_vehicle_by_id(vehicle_id, company_id)
        if not vehicle:
            raise NotFoundException("Vehicle not found")
        
        await self.db.execute(
            update(Vehicle)
            .where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(vehicle)
        
        return vehicle
    
    async def activate_vehicle(self, vehicle_id: int, company_id: int) -> Vehicle:
        """Activate vehicle"""
        vehicle = await self.get_vehicle_by_id(vehicle_id, company_id)
        if not vehicle:
            raise NotFoundException("Vehicle not found")
        
        await self.db.execute(
            update(Vehicle)
            .where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(vehicle)
        
        return vehicle
