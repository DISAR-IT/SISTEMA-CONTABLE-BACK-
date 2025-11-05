from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.warehouse import Warehouse


class WarehouseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_warehouse(self, company_id: int, data) -> Warehouse:
        warehouse = Warehouse(company_id=company_id, **data.model_dump())
        self.db.add(warehouse)
        await self.db.commit()
        await self.db.refresh(warehouse)
        return warehouse

    async def list_warehouses(self, company_id: int):
        result = await self.db.execute(select(Warehouse).where(Warehouse.company_id == company_id))
        return result.scalars().all()


