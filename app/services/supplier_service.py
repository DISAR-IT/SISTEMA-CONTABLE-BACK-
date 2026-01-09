from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.exceptions import NotFoundException, ConflictException
from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierUpdate
from app.schemas.common import PaginationParams


class SupplierService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_supplier_by_id(self, supplier_id: int, company_id: int) -> Optional[Supplier]:
        result = await self.db.execute(
            select(Supplier).where(Supplier.id == supplier_id, Supplier.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_supplier_by_identification(self, identification: str, company_id: int) -> Optional[Supplier]:
        result = await self.db.execute(
            select(Supplier).where(Supplier.identification == identification, Supplier.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_suppliers(
        self,
        company_id: int,
        pagination: PaginationParams,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Supplier], int]:
        query = select(Supplier).where(Supplier.company_id == company_id)

        if point_emission_id:
            query = query.where(Supplier.point_emission_id == point_emission_id)
        
        # Contar total
        count_query = select(Supplier.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        suppliers = result.scalars().all()
        return suppliers, total
    
    async def create_supplier(self, data: SupplierCreate, company_id: int, point_emission_id: Optional[int] = None) -> Supplier:
        # Identificación única por empresa
        existing = await self.get_supplier_by_identification(data.identification, company_id)
        if existing:
            raise ConflictException("La identificación ya está registrada en esta empresa")
        data_dict = data.dict()
        data_dict['company_id'] = company_id
        data_dict['point_emission_id'] = point_emission_id
        supplier = Supplier(**data_dict)
        self.db.add(supplier)
        await self.db.commit()
        await self.db.refresh(supplier)
        return supplier
    
    async def update_supplier(self, supplier_id: int, data: SupplierUpdate, company_id: int) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        
        if data.identification and data.identification != supplier.identification:
            existing = await self.get_supplier_by_identification(data.identification, company_id)
            if existing:
                raise ConflictException("La identificación ya está registrada en esta empresa")
        
        update_data = data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Supplier)
                .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(supplier)
        return supplier
    
    async def delete_supplier(self, supplier_id: int, company_id: int) -> bool:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            delete(Supplier)
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
        )
        await self.db.commit()
        return True
    
    async def deactivate_supplier(self, supplier_id: int, company_id: int) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            update(Supplier)
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return supplier
    
    async def activate_supplier(self, supplier_id: int, company_id: int) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            update(Supplier)
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return supplier


