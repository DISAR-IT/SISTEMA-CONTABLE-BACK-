from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.payment_form import PaymentForm
from app.schemas.payment_form import PaymentFormCreate, PaymentFormUpdate, PaymentFormSearch
from app.schemas.common import PaginationParams


class PaymentFormService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, payment_form_id: int, company_id: int) -> Optional[PaymentForm]:
        result = await self.db.execute(
            select(PaymentForm)
            .options(selectinload(PaymentForm.payment_form_sri))
            .where(PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_list(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[PaymentFormSearch] = None
    ) -> tuple[List[PaymentForm], int]:
        query = select(PaymentForm).options(
            selectinload(PaymentForm.payment_form_sri)
        ).where(PaymentForm.company_id == company_id)
        
        if search_params:
            if search_params.search:
                term = f"%{search_params.search}%"
                query = query.where(
                    (PaymentForm.code.ilike(term)) |
                    (PaymentForm.name.ilike(term))
                )
            if search_params.is_active is not None:
                query = query.where(PaymentForm.is_active == search_params.is_active)
        
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total
    
    async def create(self, data: PaymentFormCreate, company_id: int) -> PaymentForm:
        # Unicidad por company_id + code
        exists = await self.db.execute(
            select(PaymentForm).where(PaymentForm.company_id == company_id, PaymentForm.code == data.code)
        )
        if exists.scalar_one_or_none():
            raise ConflictException("El código ya está registrado en esta empresa")
        obj = PaymentForm(company_id=company_id, **data.model_dump())
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj
    
    async def update(self, payment_form_id: int, company_id: int, data: PaymentFormUpdate) -> PaymentForm:
        obj = await self.get_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if 'code' in update_data and update_data['code'] != obj.code:
            exists = await self.db.execute(
                select(PaymentForm).where(PaymentForm.company_id == company_id, PaymentForm.code == update_data['code'])
            )
            if exists.scalar_one_or_none():
                raise ConflictException("El código ya está registrado en esta empresa")
        if update_data:
            await self.db.execute(
                update(PaymentForm)
                .where(PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(obj)
        return obj
    
    async def delete(self, payment_form_id: int, company_id: int) -> bool:
        obj = await self.get_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")
        await self.db.execute(
            delete(PaymentForm).where(PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id)
        )
        await self.db.commit()
        return True


