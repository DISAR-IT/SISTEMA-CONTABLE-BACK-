from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from datetime import date
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.credit_note import CreditNote, CreditNoteItem
from app.models.invoice import Invoice, InvoiceStatus
from app.models.client import Client
from app.models.product import Product
from app.models.service import Service
from app.models.establishment import Establishment
from app.schemas.credit_note import CreditNoteCreate, CreditNoteUpdate, CreditNoteStatusUpdate
from app.schemas.common import PaginationParams


class CreditNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, credit_note_id: int, company_id: int) -> Optional[CreditNote]:
        result = await self.db.execute(
            select(CreditNote)
            .options(
                selectinload(CreditNote.client),
                selectinload(CreditNote.created_by_user),
                selectinload(CreditNote.items).selectinload(CreditNoteItem.product),
                selectinload(CreditNote.items).selectinload(CreditNoteItem.service),
                selectinload(CreditNote.invoice)
            )
            .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_list(self, company_id: int, pagination: PaginationParams) -> tuple[List[CreditNote], int]:
        query = select(CreditNote).options(
            selectinload(CreditNote.client),
            selectinload(CreditNote.created_by_user),
            selectinload(CreditNote.items).selectinload(CreditNoteItem.product),
            selectinload(CreditNote.items).selectinload(CreditNoteItem.service),
            selectinload(CreditNote.invoice)
        ).where(CreditNote.company_id == company_id)

        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where((CreditNote.invoice_number.ilike(search_term)) | (CreditNote.notes.ilike(search_term)))

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, data: CreditNoteCreate, company_id: int, user_id: int) -> CreditNote:
        # Validar factura origen
        invoice_result = await self.db.execute(
            select(Invoice).where(Invoice.id == data.invoice_id, Invoice.company_id == company_id)
        )
        invoice = invoice_result.scalar_one_or_none()
        if not invoice:
            raise NotFoundException("Factura origen no encontrada")

        # Validar cliente
        client_result = await self.db.execute(
            select(Client).where(Client.id == data.client_id, Client.company_id == company_id)
        )
        client = client_result.scalar_one_or_none()
        if not client:
            raise NotFoundException("Cliente no encontrado")

        # Validar establecimiento
        est_result = await self.db.execute(
            select(Establishment).where(Establishment.id == data.establishment_id, Establishment.company_id == company_id)
        )
        establishment = est_result.scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")

        payload = data.model_dump(exclude={'items'})
        payload['company_id'] = company_id
        payload['created_by_user_id'] = user_id
        payload['access_code'] = ''.join(secrets.choice('0123456789') for _ in range(49))
        if 'ice_amount' in payload and payload['ice_amount'] is not None:
            payload['ice_amount'] = str(payload['ice_amount'])
        # Normalizar type_emission_invoice
        if 'type_emission_invoice' in payload and payload['type_emission_invoice']:
            payload['type_emission_invoice'] = str(payload['type_emission_invoice']).strip().lower()

        credit_note = CreditNote(**payload)
        self.db.add(credit_note)
        await self.db.flush()

        for item in data.items:
            if item.product_id:
                product_result = await self.db.execute(
                    select(Product).where(Product.id == item.product_id, Product.company_id == company_id)
                )
                product = product_result.scalar_one_or_none()
                if not product:
                    raise NotFoundException(f"Producto con ID {item.product_id} no encontrado")

            if item.service_id:
                service_result = await self.db.execute(
                    select(Service).where(Service.id == item.service_id, Service.company_id == company_id)
                )
                service = service_result.scalar_one_or_none()
                if not service:
                    raise NotFoundException(f"Servicio con ID {item.service_id} no encontrado")

            cn_item = CreditNoteItem(
                credit_note_id=credit_note.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount,
            )
            self.db.add(cn_item)

        await self.db.commit()
        created = await self.get_by_id(credit_note.id, company_id)
        return created

    async def update(self, credit_note_id: int, company_id: int, data: CreditNoteUpdate) -> CreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
        if 'type_emission_invoice' in update_data and update_data['type_emission_invoice'] is not None:
            update_data['type_emission_invoice'] = str(update_data['type_emission_invoice']).strip().lower()
        if update_data:
            await self.db.execute(
                update(CreditNote)
                .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(cn)
        return cn

    async def update_status(self, credit_note_id: int, company_id: int, data: CreditNoteStatusUpdate) -> CreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(CreditNote)
                .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(cn)
        return cn

    async def delete(self, credit_note_id: int, company_id: int) -> bool:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        await self.db.delete(cn)
        await self.db.commit()
        return True

    async def cancel(self, credit_note_id: int, company_id: int) -> CreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        if cn.status == InvoiceStatus.CANCELLED:
            raise ConflictException("La nota de crédito ya está cancelada")
        await self.db.execute(
            update(CreditNote)
            .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
            .values(status=InvoiceStatus.CANCELLED.value)
        )
        await self.db.commit()
        await self.db.refresh(cn)
        return cn


