from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from app.models.establishment import Establishment
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import PaginationParams


class EstablishmentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, establishment_id: int, company_id: int) -> Optional[Establishment]:
        result = await self.db.execute(
            select(Establishment).where(Establishment.id == establishment_id, Establishment.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_list(self, company_id: int, pagination: PaginationParams) -> tuple[List[Establishment], int]:
        query = select(Establishment).where(Establishment.company_id == company_id)
        count_query = select(Establishment.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())

        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, company_id: int, data: dict) -> Establishment:
        # Unicidad por company_id + code
        existing = await self.db.execute(
            select(Establishment).where(
                Establishment.company_id == company_id,
                Establishment.code == data["code"]
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException("El código ya existe en esta empresa")

        item = Establishment(company_id=company_id, **data)
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def update(self, establishment_id: int, company_id: int, data: dict) -> Establishment:
        item = await self.get_by_id(establishment_id, company_id)
        if not item:
            raise NotFoundException("Establecimiento no encontrado")

        # Validar unicidad si se cambia el code
        if "code" in data and data["code"] != item.code:
            existing = await self.db.execute(
                select(Establishment).where(
                    Establishment.company_id == company_id,
                    Establishment.code == data["code"]
                )
            )
            if existing.scalar_one_or_none():
                raise ConflictException("El código ya existe en esta empresa")

        await self.db.execute(
            update(Establishment)
            .where(Establishment.id == establishment_id, Establishment.company_id == company_id)
            .values(**data)
        )
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def delete(self, establishment_id: int, company_id: int) -> bool:
        item = await self.get_by_id(establishment_id, company_id)
        if not item:
            raise NotFoundException("Establecimiento no encontrado")

        await self.db.execute(
            delete(Establishment)
            .where(Establishment.id == establishment_id, Establishment.company_id == company_id)
        )
        await self.db.commit()
        return True
