from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.payment_form import PaymentForm
from app.schemas.payment_form import (
    PaymentFormCreate,
    PaymentFormUpdate,
    PaymentFormSearch,
)
from app.schemas.common import PaginationParams


class PaymentFormService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_payment_form_by_id(
        self, payment_form_id: int, company_id: int
    ) -> Optional[PaymentForm]:
        """Obtener forma de pago por ID y empresa"""
        result = await self.db.execute(
            select(PaymentForm)
            .options(
                selectinload(PaymentForm.payment_form_sri),
                selectinload(PaymentForm.sell_account),
                selectinload(PaymentForm.buy_account),
            )
            .where(
                PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id
            )
        )
        return result.scalar_one_or_none()

    async def get_payment_form_by_code(
        self, code: str, company_id: int
    ) -> Optional[PaymentForm]:
        """Obtener forma de pago por código y empresa"""
        result = await self.db.execute(
            select(PaymentForm).where(
                PaymentForm.code == code, PaymentForm.company_id == company_id
            )
        )
        return result.scalar_one_or_none()

    async def get_payment_forms(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[PaymentFormSearch] = None,
        emission_point_id: Optional[int] = None,
    ) -> tuple[List[PaymentForm], int]:
        """Obtener lista de formas de pago con paginación filtradas por empresa y punto de emisión opcional"""
        query = (
            select(PaymentForm)
            .options(
                selectinload(PaymentForm.payment_form_sri),
                selectinload(PaymentForm.sell_account),
                selectinload(PaymentForm.buy_account),
            )
            .where(PaymentForm.company_id == company_id)
        )

        # Filtrar por punto de emisión si se proporciona
        if emission_point_id:
            query = query.where(PaymentForm.point_emission_id == emission_point_id)

        if search_params:
            if search_params.search:
                term = f"%{search_params.search}%"
                query = query.where(
                    (PaymentForm.code.ilike(term)) | (PaymentForm.name.ilike(term))
                )
            if search_params.is_active is not None:
                query = query.where(PaymentForm.is_active == search_params.is_active)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()

        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create_payment_form(
        self,
        data: PaymentFormCreate,
        company_id: int,
        emission_point_id: Optional[int] = None,
    ) -> PaymentForm:
        """Crear nueva forma de pago"""
        # Verificar código único en la empresa
        existing = await self.get_payment_form_by_code(data.code, company_id)
        if existing:
            raise ConflictException("El código ya está registrado en esta empresa")

        data_dict = data.model_dump()
        data_dict["company_id"] = company_id

        # Asignar punto de emisión si se proporciona
        if emission_point_id:
            data_dict["point_emission_id"] = emission_point_id

        obj = PaymentForm(**data_dict)
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def update_payment_form(
        self, payment_form_id: int, company_id: int, data: PaymentFormUpdate
    ) -> PaymentForm:
        """Actualizar forma de pago"""
        obj = await self.get_payment_form_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")

        update_data = data.model_dump(exclude_unset=True)

        # Verificar unicidad del código si cambia
        if "code" in update_data and update_data["code"] != obj.code:
            existing = await self.get_payment_form_by_code(
                update_data["code"], company_id
            )
            if existing:
                raise ConflictException("El código ya está registrado en esta empresa")

        if update_data:
            await self.db.execute(
                update(PaymentForm)
                .where(
                    PaymentForm.id == payment_form_id,
                    PaymentForm.company_id == company_id,
                )
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(obj)
        return obj

    async def delete_payment_form(self, payment_form_id: int, company_id: int) -> bool:
        """Eliminar forma de pago"""
        obj = await self.get_payment_form_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")
        await self.db.execute(
            delete(PaymentForm).where(
                PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id
            )
        )
        await self.db.commit()
        return True

    async def deactivate_payment_form(
        self, payment_form_id: int, company_id: int
    ) -> PaymentForm:
        """Desactivar forma de pago"""
        obj = await self.get_payment_form_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")

        await self.db.execute(
            update(PaymentForm)
            .where(
                PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id
            )
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def activate_payment_form(
        self, payment_form_id: int, company_id: int
    ) -> PaymentForm:
        """Activar forma de pago"""
        obj = await self.get_payment_form_by_id(payment_form_id, company_id)
        if not obj:
            raise NotFoundException("Forma de pago no encontrada")

        await self.db.execute(
            update(PaymentForm)
            .where(
                PaymentForm.id == payment_form_id, PaymentForm.company_id == company_id
            )
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(obj)
        return obj
