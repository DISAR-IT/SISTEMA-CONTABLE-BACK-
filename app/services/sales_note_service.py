from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.sales_note import SalesNote, SalesNoteItem, SalesNoteStatus
from app.models.client import Client
from app.models.product import Product
from app.models.establishment import Establishment
from app.schemas.sales_note import SalesNoteCreate, SalesNoteUpdate
from app.schemas.common import PaginationParams


class SalesNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, sales_note_id: int, company_id: int) -> Optional[SalesNote]:
        result = await self.db.execute(
            select(SalesNote)
            .options(
                selectinload(SalesNote.client),
                selectinload(SalesNote.items).selectinload(SalesNoteItem.product)
            )
            .where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list(self, company_id: int, pagination: PaginationParams) -> tuple[List[SalesNote], int]:
        query = (
            select(SalesNote)
            .options(
                selectinload(SalesNote.items).selectinload(SalesNoteItem.product),
                selectinload(SalesNote.client)
            )
            .where(SalesNote.company_id == company_id, SalesNote.deleted_at.is_(None))
            .order_by(SalesNote.id.desc())
        )

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()

        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        return result.scalars().all(), total

    async def create(self, data: SalesNoteCreate, company_id: int) -> SalesNote:
        # Validar cliente pertenece a la compañía
        client = (await self.db.execute(
            select(Client).where(Client.id == data.client_id, Client.company_id == company_id)
        )).scalar_one_or_none()
        if not client:
            raise NotFoundException("Cliente no encontrado")

        # Validar establecimiento pertenece a la compañía
        establishment = (await self.db.execute(
            select(Establishment).where(Establishment.id == data.establishment_id, Establishment.company_id == company_id)
        )).scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado")

        sales_note = SalesNote(
            company_id=company_id,
            client_id=data.client_id,
            establishment_id=data.establishment_id,
            emission_date=data.emission_date,
            subtotal=data.subtotal,
            tax=data.tax,
            total=data.total,
            status=data.status,
            observation=data.observation,
        )

        self.db.add(sales_note)
        await self.db.flush()

        # Crear items
        for item in data.items:
            product = (await self.db.execute(select(Product).where(Product.id == item.product_id, Product.company_id == company_id))).scalar_one_or_none()
            if not product:
                raise NotFoundException("Producto no encontrado")
            # Autocompletar precio unitario si no viene o viene 0
            unit_price = item.unit_price if item.unit_price and item.unit_price > 0 else product.unit_price
            # Recalcular total del ítem si no viene o viene 0: (qty * unit_price) - discount + tax_value
            raw_total = (item.quantity * unit_price) - (item.discount or 0)
            computed_total = raw_total + (item.tax_value or 0)
            total = item.total if item.total and item.total > 0 else computed_total

            sn_item = SalesNoteItem(
                sales_note_id=sales_note.id,
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price=unit_price,
                discount=item.discount or 0,
                tax_value=item.tax_value or 0,
                total=total,
            )
            self.db.add(sn_item)

        await self.db.commit()
        # Reconsultar con relaciones cargadas para evitar lazy-load en el endpoint
        return await self.get_by_id(sales_note.id, company_id)

    async def update(self, sales_note_id: int, company_id: int, data: SalesNoteUpdate) -> SalesNote:
        sales_note = await self.get_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")

        update_data = data.model_dump(exclude_unset=True)

        # Si cambian referencias, validar
        if 'client_id' in update_data:
            client = (await self.db.execute(select(Client).where(Client.id == update_data['client_id'], Client.company_id == company_id))).scalar_one_or_none()
            if not client:
                raise NotFoundException("Cliente no encontrado")
        if 'establishment_id' in update_data:
            establishment = (await self.db.execute(select(Establishment).where(Establishment.id == update_data['establishment_id'], Establishment.company_id == company_id))).scalar_one_or_none()
            if not establishment:
                raise NotFoundException("Establecimiento no encontrado")

        for field, value in update_data.items():
            if field != 'items':
                setattr(sales_note, field, value)

        # Si envían items, reemplazar todos
        if 'items' in update_data and update_data['items'] is not None:
            sales_note.items.clear()
            await self.db.flush()
            for item in update_data['items']:
                product = (await self.db.execute(select(Product).where(Product.id == item.product_id, Product.company_id == company_id))).scalar_one_or_none()
                if not product:
                    raise NotFoundException("Producto no encontrado")
                # Autocompletar precio unitario y total si no vienen
                unit_price = item.unit_price if item.unit_price and item.unit_price > 0 else product.unit_price
                raw_total = (item.quantity * unit_price) - (item.discount or 0)
                computed_total = raw_total + (item.tax_value or 0)
                total = item.total if item.total and item.total > 0 else computed_total

                sn_item = SalesNoteItem(
                    sales_note_id=sales_note.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    unit_price=unit_price,
                    discount=item.discount or 0,
                    tax_value=item.tax_value or 0,
                    total=total,
                )
                self.db.add(sn_item)

        await self.db.commit()
        # Reconsultar con relaciones cargadas para evitar lazy-load en el endpoint
        return await self.get_by_id(sales_note.id, company_id)

    async def update_status(self, sales_note_id: int, company_id: int, status: SalesNoteStatus) -> SalesNote:
        sales_note = await self.get_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        sales_note.status = status
        await self.db.commit()
        await self.db.refresh(sales_note)
        return sales_note

    async def delete(self, sales_note_id: int, company_id: int) -> None:
        sales_note = await self.get_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        # Soft delete
        from datetime import datetime as dt
        sales_note.deleted_at = dt.utcnow()
        await self.db.commit()


