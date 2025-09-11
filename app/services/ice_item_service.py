from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.exceptions import NotFoundException, ConflictException
from app.models.ice_item import ICEItem
from app.schemas.ice_item import ICEItemCreate, ICEItemUpdate, ICEItemSearch
from app.schemas.common import PaginationParams


class ICEItemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, item_id: int) -> Optional[ICEItem]:
        result = await self.db.execute(select(ICEItem).where(ICEItem.id == item_id))
        return result.scalar_one_or_none()

    async def get_by_code_and_year(self, code: str, effective_year: int) -> Optional[ICEItem]:
        result = await self.db.execute(
            select(ICEItem).where(ICEItem.code == code, ICEItem.effective_year == effective_year)
        )
        return result.scalar_one_or_none()

    async def list_items(
        self,
        pagination: PaginationParams,
        search_params: Optional[ICEItemSearch] = None
    ) -> tuple[List[ICEItem], int]:
        query = select(ICEItem)

        if search_params:
            if search_params.search:
                like = f"%{search_params.search}%"
                query = query.where((ICEItem.code.ilike(like)) | (ICEItem.description.ilike(like)))
            if search_params.effective_year is not None:
                query = query.where(ICEItem.effective_year == search_params.effective_year)
            if search_params.rate_type is not None:
                query = query.where(ICEItem.rate_type == search_params.rate_type)

        count_query = select(ICEItem.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())

        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create_item(self, data: ICEItemCreate) -> ICEItem:
        existing = await self.get_by_code_and_year(data.code, data.effective_year)
        if existing:
            raise ConflictException("Ya existe un ICE Item con ese código y año")

        item = ICEItem(**data.dict())
        self.db.add(item)
        await self.db.commit()
        await self.db.refresh(item)
        return item

    async def update_item(self, item_id: int, data: ICEItemUpdate) -> ICEItem:
        item = await self.get_by_id(item_id)
        if not item:
            raise NotFoundException("ICE Item no encontrado")

        update_data = data.model_dump(exclude_unset=True)

        # If code or year changes, enforce uniqueness for (code, effective_year)
        new_code = update_data.get("code", item.code)
        new_year = update_data.get("effective_year", item.effective_year)
        if new_code != item.code or new_year != item.effective_year:
            conflict = await self.get_by_code_and_year(new_code, new_year)
            if conflict and conflict.id != item.id:
                raise ConflictException("Ya existe un ICE Item con ese código y año")

        if update_data:
            await self.db.execute(
                update(ICEItem).where(ICEItem.id == item_id).values(**update_data)
            )
            await self.db.flush()
            await self.db.refresh(item)
            await self.db.commit()

        return item

    async def delete_item(self, item_id: int) -> bool:
        item = await self.get_by_id(item_id)
        if not item:
            raise NotFoundException("ICE Item no encontrado")

        await self.db.execute(delete(ICEItem).where(ICEItem.id == item_id))
        await self.db.commit()
        return True


