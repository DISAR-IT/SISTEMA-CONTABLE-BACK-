from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.debit_note import DebitNote, DebitNoteReason
from app.models.ice_item import ICEItem
from app.models.invoice import Invoice, InvoiceStatus
from app.models.client import Client
from app.models.establishment import Establishment
from app.schemas.debit_note import DebitNoteCreate, DebitNoteUpdate, DebitNoteStatusUpdate
from app.schemas.common import PaginationParams


class DebitNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, debit_note_id: int, company_id: int) -> Optional[DebitNote]:
        result = await self.db.execute(
            select(DebitNote)
            .options(
                selectinload(DebitNote.client),
                selectinload(DebitNote.created_by_user),
                selectinload(DebitNote.reasons),
                selectinload(DebitNote.invoice)
            )
            .where(DebitNote.id == debit_note_id, DebitNote.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_list(self, company_id: int, pagination: PaginationParams, point_emission_id: Optional[int] = None) -> tuple[List[DebitNote], int]:
        query = select(DebitNote).options(
            selectinload(DebitNote.client),
            selectinload(DebitNote.created_by_user),
            selectinload(DebitNote.reasons),
            selectinload(DebitNote.invoice)
        ).where(DebitNote.company_id == company_id)
        
        if point_emission_id:
            query = query.where(DebitNote.point_emission_id == point_emission_id)

        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where((DebitNote.invoice_number.ilike(search_term)) | (DebitNote.notes.ilike(search_term)))

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, data: DebitNoteCreate, company_id: int, user_id: int, point_emission_id: Optional[int] = None) -> DebitNote:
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

        payload = data.model_dump(exclude={'reasons'})
        payload['company_id'] = company_id
        payload['created_by_user_id'] = user_id
        if point_emission_id:
            payload['point_emission_id'] = point_emission_id
        payload['access_code'] = ''.join(secrets.choice('0123456789') for _ in range(49))
        if 'ice_amount' in payload and payload['ice_amount'] is not None:
            payload['ice_amount'] = str(payload['ice_amount'])
        # Normalizar type_emission_invoice
        if 'type_emission_invoice' in payload and payload['type_emission_invoice']:
            payload['type_emission_invoice'] = str(payload['type_emission_invoice']).strip().lower()

        debit_note = DebitNote(**payload)
        self.db.add(debit_note)
        await self.db.flush()

        for reason in data.reasons:
            # Validar ice_item_id si viene provisto
            ice_item_id_value = getattr(reason, 'ice_item_id', None)
            if ice_item_id_value is not None:
                ice_result = await self.db.execute(select(ICEItem).where(ICEItem.id == ice_item_id_value))
                ice_item = ice_result.scalar_one_or_none()
                if not ice_item:
                    raise NotFoundException("ICE Item no encontrado en reason")
            dn_reason = DebitNoteReason(
                debit_note_id=debit_note.id,
                description=reason.description,
                quantity=reason.quantity,
                unit_price=reason.unit_price,
                discount_percentage=reason.discount_percentage,
                subtotal=reason.subtotal,
                iva_amount=reason.iva_amount,
                ice_amount=reason.ice_amount,
                irbpnr_amount=reason.irbpnr_amount,
                total_amount=reason.total_amount,
                ice_item_id=ice_item_id_value,
            )
            self.db.add(dn_reason)

        await self.db.commit()
        created = await self.get_by_id(debit_note.id, company_id)
        return created

    async def update(self, debit_note_id: int, company_id: int, data: DebitNoteUpdate) -> DebitNote:
        dn = await self.get_by_id(debit_note_id, company_id)
        if not dn:
            raise NotFoundException("Nota de débito no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
        if 'type_emission_invoice' in update_data and update_data['type_emission_invoice'] is not None:
            update_data['type_emission_invoice'] = str(update_data['type_emission_invoice']).strip().lower()
        if update_data:
            await self.db.execute(
                update(DebitNote)
                .where(DebitNote.id == debit_note_id, DebitNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(dn)
        return dn

    async def update_status(self, debit_note_id: int, company_id: int, data: DebitNoteStatusUpdate) -> DebitNote:
        dn = await self.get_by_id(debit_note_id, company_id)
        if not dn:
            raise NotFoundException("Nota de débito no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(DebitNote)
                .where(DebitNote.id == debit_note_id, DebitNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(dn)
        return dn

    async def delete(self, debit_note_id: int, company_id: int) -> bool:
        dn = await self.get_by_id(debit_note_id, company_id)
        if not dn:
            raise NotFoundException("Nota de débito no encontrada")
        await self.db.delete(dn)
        await self.db.commit()
        return True

    async def cancel(self, debit_note_id: int, company_id: int) -> DebitNote:
        dn = await self.get_by_id(debit_note_id, company_id)
        if not dn:
            raise NotFoundException("Nota de débito no encontrada")
        if dn.status == InvoiceStatus.CANCELLED:
            raise ConflictException("La nota de débito ya está cancelada")
        await self.db.execute(
            update(DebitNote)
            .where(DebitNote.id == debit_note_id, DebitNote.company_id == company_id)
            .values(status=InvoiceStatus.CANCELLED.value)
        )
        await self.db.commit()
        await self.db.refresh(dn)
        return dn


