from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.exceptions import NotFoundException
from app.models.payment_form_sri import PaymentFormSRI
from app.schemas.payment_form_sri import PaymentFormSRISearch
from app.schemas.common import PaginationParams


class PaymentFormSRIService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, payment_form_sri_id: int) -> Optional[PaymentFormSRI]:
        result = await self.db.execute(
            select(PaymentFormSRI).where(PaymentFormSRI.id == payment_form_sri_id)
        )
        return result.scalar_one_or_none()
    
    async def get_list(
        self,
        pagination: PaginationParams,
        search_params: Optional[PaymentFormSRISearch] = None
    ) -> tuple[List[PaymentFormSRI], int]:
        query = select(PaymentFormSRI)
        
        if search_params:
            if search_params.search:
                term = f"%{search_params.search}%"
                query = query.where(
                    (PaymentFormSRI.code.ilike(term)) |
                    (PaymentFormSRI.name.ilike(term))
                )
            if search_params.is_active is not None:
                query = query.where(PaymentFormSRI.is_active == search_params.is_active)
        
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total


