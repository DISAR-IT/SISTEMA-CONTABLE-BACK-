from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from datetime import date
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.credit_note import CreditNote, CreditNoteItem
from app.models.invoice import Invoice, InvoiceStatus
from app.models.sales_note import SalesNote
from app.models.client import Client
from app.models.product import Product
from app.models.service import Service
from app.models.establishment import Establishment
from app.schemas.credit_note import CreditNoteCreate, CreditNoteUpdate, CreditNoteStatusUpdate
from app.schemas.common import PaginationParams


class CreditNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_next_credit_note_number(self, company_id: int, establishment_id: int) -> str:
        """Obtener el siguiente número secuencial formateado por serie.
        Formato: EEE-PPP-SSSSSSSSS
        - EEE: establecimiento con 3 dígitos (zfill)
        - PPP: punto de emisión (por ahora fijo '001')
        - SSSSSSSSS: secuencial de 9 dígitos
        El secuencial se incrementa en base a la última nota de crédito de la empresa y del establecimiento.
        """
        result = await self.db.execute(
            select(CreditNote)
            .where(
                CreditNote.company_id == company_id,
                CreditNote.establishment_id == establishment_id
            )
            .order_by(CreditNote.created_at.desc())
            .limit(1)
        )
        last_credit_note = result.scalar_one_or_none()
        estab_code = str(establishment_id).zfill(3)
        pto_emision = "001"
        if not last_credit_note or not getattr(last_credit_note, "credit_note_number", None):
            next_seq = "000000001"
            return f"{estab_code}-{pto_emision}-{next_seq}"
        try:
            last_num_str = str(last_credit_note.credit_note_number)
            # Tomar los últimos 9 dígitos del credit_note_number (ignorando separadores)
            digits = "".join(ch for ch in last_num_str if ch.isdigit())
            last_seq = int(digits[-9:]) if digits else 0
            next_seq = str(last_seq + 1).zfill(9)
            return f"{estab_code}-{pto_emision}-{next_seq}"
        except Exception:
            # Si no se puede parsear, reiniciar secuencia
            return f"{estab_code}-{pto_emision}-000000001"

    async def get_by_id(self, credit_note_id: int, company_id: int) -> Optional[CreditNote]:
        result = await self.db.execute(
            select(CreditNote)
            .options(
                selectinload(CreditNote.client),
                selectinload(CreditNote.created_by_user),
                selectinload(CreditNote.items).selectinload(CreditNoteItem.product),
                selectinload(CreditNote.items).selectinload(CreditNoteItem.service),
                selectinload(CreditNote.invoice),
                selectinload(CreditNote.sales_note)
            )
            .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_list(self, company_id: int, pagination: PaginationParams, establishment_id: Optional[int] = None) -> tuple[List[CreditNote], int]:
        query = select(CreditNote).options(
            selectinload(CreditNote.client),
            selectinload(CreditNote.created_by_user),
            selectinload(CreditNote.items).selectinload(CreditNoteItem.product),
            selectinload(CreditNote.items).selectinload(CreditNoteItem.service),
            selectinload(CreditNote.invoice),
            selectinload(CreditNote.sales_note)
        ).where(CreditNote.company_id == company_id)

        if establishment_id:
            query = query.where(CreditNote.establishment_id == establishment_id)

        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where(
                (CreditNote.credit_note_number.ilike(search_term)) | 
                (CreditNote.document_number.ilike(search_term)) | 
                (CreditNote.notes.ilike(search_term))
            )

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        query = query.order_by(CreditNote.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, data: CreditNoteCreate, company_id: int, user_id: int, establishment_id: int) -> CreditNote:
        # Validar establecimiento
        est_result = await self.db.execute(
            select(Establishment).where(Establishment.id == establishment_id, Establishment.company_id == company_id)
        )
        establishment = est_result.scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")

        # Validar documento origen según el tipo
        document_type = data.document.type
        document_id = data.document.id
        
        invoice = None
        sales_note = None
        
        if document_type == "invoice":
            invoice_result = await self.db.execute(
                select(Invoice).where(Invoice.id == document_id, Invoice.company_id == company_id)
            )
            invoice = invoice_result.scalar_one_or_none()
            if not invoice:
                raise NotFoundException("Factura origen no encontrada")
        elif document_type == "sales_note":
            sales_note_result = await self.db.execute(
                select(SalesNote).where(SalesNote.id == document_id, SalesNote.company_id == company_id)
            )
            sales_note = sales_note_result.scalar_one_or_none()
            if not sales_note:
                raise NotFoundException("Nota de venta origen no encontrada")

        # Validar cliente
        client_result = await self.db.execute(
            select(Client).where(Client.id == data.client_id, Client.company_id == company_id)
        )
        client = client_result.scalar_one_or_none()
        if not client:
            raise NotFoundException("Cliente no encontrado")

        # Autogenerar número de nota de crédito
        credit_note_number = await self._get_next_credit_note_number(company_id, establishment_id)

        # Preparar payload
        payload = data.model_dump(exclude={'items', 'document', 'establishment_id'})
        payload['company_id'] = company_id
        payload['created_by_user_id'] = user_id
        payload['establishment_id'] = establishment_id
        payload['credit_note_number'] = credit_note_number
        payload['document_type'] = document_type
        payload['document_number'] = data.invoice_number  # Número del documento origen
        payload['invoice_id'] = invoice.id if invoice else None
        payload['sales_note_id'] = sales_note.id if sales_note else None
        payload['status'] = InvoiceStatus.AUTHORIZED  # Crear directamente autorizada
        payload['access_code'] = ''.join(secrets.choice('0123456789') for _ in range(49))
        
        if 'ice_amount' in payload and payload['ice_amount'] is not None:
            payload['ice_amount'] = str(payload['ice_amount'])
        # Normalizar type_emission_invoice
        if 'type_emission_invoice' in payload and payload['type_emission_invoice']:
            payload['type_emission_invoice'] = str(payload['type_emission_invoice']).strip().lower()

        credit_note = CreditNote(**payload)
        self.db.add(credit_note)
        await self.db.flush()

        # Crear items (ya no se validan productos/servicios obligatoriamente)
        for item in data.items:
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


