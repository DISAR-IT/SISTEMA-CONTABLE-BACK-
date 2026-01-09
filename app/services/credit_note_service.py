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
from app.models.receivables import AccountReceivable, AccountsReceivableStatus
from app.models.payment_receipt import PaymentReceipt, PaymentReceiptItem, PaymentReceiptMethod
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

    async def get_list(self, company_id: int, pagination: PaginationParams, establishment_id: Optional[int] = None, point_emission_id: Optional[int] = None) -> tuple[List[CreditNote], int]:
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
            
        if point_emission_id:
            query = query.where(CreditNote.point_emission_id == point_emission_id)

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

    async def create(self, data: CreditNoteCreate, company_id: int, user_id: int, establishment_id: int, point_emission_id: Optional[int] = None) -> CreditNote:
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

        # Preparar payload - solo incluir campos que existen en el modelo
        payload = data.model_dump(exclude={'items', 'document', 'establishment_id', 'invoice_number'})
        
        # Campos del modelo CreditNote
        model_fields = {
            'company_id': company_id,
            'created_by_user_id': user_id,
            'establishment_id': establishment_id,
            'point_emission_id': point_emission_id,
            'credit_note_number': credit_note_number,
            'document_type': document_type,
            'document_number': data.invoice_number,  # Número del documento origen
            'invoice_id': invoice.id if invoice else None,
            'sales_note_id': sales_note.id if sales_note else None,
            'client_id': payload.get('client_id'),
            'tipo_nc': payload.get('tipo_nc'),
            'type_emission_invoice': str(payload.get('type_emission_invoice', '')).strip().lower() if payload.get('type_emission_invoice') else 'electronico',
            'issue_date': payload.get('issue_date'),
            'due_date': payload.get('due_date') or payload.get('issue_date'),  # Usar issue_date si no hay due_date
            'payment_date': payload.get('payment_date'),
            'notes': payload.get('notes'),
            'terms_conditions': payload.get('terms_conditions'),
            'no_authorization': payload.get('no_authorization'),
            'reason': payload.get('reason'),
            'status': InvoiceStatus.AUTHORIZED.value,  # Usar el valor del enum
            'payment_method': payload.get('payment_method'),  # Puede ser None o string
            'subtotal_15': payload.get('subtotal_15', 0),
            'subtotal_5': payload.get('subtotal_5', 0),
            'subtotal_0': payload.get('subtotal_0', 0),
            'subtotal_objeto': payload.get('subtotal_objeto', 0),
            'subtotal_exento': payload.get('subtotal_exento', 0),
            'subtotal_sin_impuestos': payload.get('subtotal_sin_impuestos', 0),
            'iva_amount_15': payload.get('iva_amount_15', 0),
            'iva_amount_5': payload.get('iva_amount_5', 0),
            'ice_amount': str(payload.get('ice_amount', '0')),
            'irbpnr_amount': payload.get('irbpnr_amount', 0),
            'discount_amount': payload.get('discount_amount', 0),
            'total_amount': payload.get('total_amount', 0),
            'access_code': ''.join(secrets.choice('0123456789') for _ in range(49))
        }
        
        # Convertir payment_method a enum si es string
        if model_fields['payment_method'] and isinstance(model_fields['payment_method'], str):
            try:
                from app.models.common import PaymentMethod
                model_fields['payment_method'] = PaymentMethod(model_fields['payment_method'].lower())
            except (ValueError, AttributeError):
                model_fields['payment_method'] = None

        credit_note = CreditNote(**model_fields)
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
        
        # Verificar si se debe crear un payment_receipt automáticamente
        # Si en reason hay la palabra "descuento" (case-insensitive) y hay un document.id
        if data.reason and data.document and data.document.id:
            reason_lower = data.reason.lower()
            if "descuento" in reason_lower:
                await self._create_payment_receipt_for_discount(
                    credit_note=created,
                    company_id=company_id,
                    document_id=data.document.id,
                    document_type=data.document.type,
                    reason=data.reason
                )
        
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

    async def _create_payment_receipt_for_discount(
        self,
        credit_note: CreditNote,
        company_id: int,
        document_id: int,
        document_type: str,
        reason: str
    ):
        """Crea automáticamente un payment_receipt cuando se detecta 'descuento' en el reason"""
        from decimal import Decimal
        
        # Obtener las AccountReceivable relacionadas al documento
        if document_type == "invoice":
            receivables_result = await self.db.execute(
                select(AccountReceivable)
                .where(
                    AccountReceivable.invoice_id == document_id,
                    AccountReceivable.company_id == company_id,
                    AccountReceivable.client_id == credit_note.client_id
                )
            )
        elif document_type == "sales_note":
            receivables_result = await self.db.execute(
                select(AccountReceivable)
                .where(
                    AccountReceivable.sales_note_id == document_id,
                    AccountReceivable.company_id == company_id,
                    AccountReceivable.client_id == credit_note.client_id
                )
            )
        else:
            return  # No crear payment_receipt si el tipo de documento no es válido
        
        receivables = receivables_result.scalars().all()
        
        if not receivables:
            return  # No hay cuentas por cobrar relacionadas, no crear payment_receipt
        
        # Calcular el monto total disponible en las AccountReceivable
        total_available = sum(Decimal(str(r.balance)) for r in receivables if r.balance and r.balance > 0)
        
        if total_available == 0:
            return  # No hay balance disponible, no crear payment_receipt
        
        # El monto del payment_receipt será el total_amount de la nota de crédito
        receipt_amount = Decimal(str(credit_note.total_amount))
        
        # Si el monto de la nota de crédito es mayor al disponible, usar el disponible
        amount_to_apply = min(receipt_amount, total_available)
        
        # Crear el payment_receipt
        payment_receipt = PaymentReceipt(
            company_id=company_id,
            client_id=credit_note.client_id,
            date=credit_note.issue_date,
            description=f"N/C - {credit_note.credit_note_number} - {reason}",
            total_amount=amount_to_apply
        )
        self.db.add(payment_receipt)
        await self.db.flush()
        
        # Crear los items del payment_receipt
        # Filtrar solo las receivables con balance > 0
        receivables_with_balance = [r for r in receivables if r.balance and Decimal(str(r.balance)) > 0]
        
        if not receivables_with_balance:
            # Si no hay receivables con balance, eliminar el payment_receipt creado
            await self.db.delete(payment_receipt)
            await self.db.commit()
            return
        
        # Distribuir el monto proporcionalmente entre las AccountReceivable
        remaining_amount = amount_to_apply
        for i, receivable in enumerate(receivables_with_balance):
            receivable_balance = Decimal(str(receivable.balance))
            
            if i == len(receivables_with_balance) - 1:
                # Último item, usar el monto restante para evitar problemas de redondeo
                item_amount = remaining_amount
            else:
                # Distribuir proporcionalmente
                proportion = receivable_balance / total_available
                item_amount = (amount_to_apply * proportion).quantize(Decimal('0.01'))
                remaining_amount -= item_amount
            
            # Asegurar que no exceda el balance disponible
            item_amount = min(item_amount, receivable_balance)
            
            if item_amount > 0:
                receipt_item = PaymentReceiptItem(
                    receipt_id=payment_receipt.id,
                    accounts_receivable_id=receivable.id,
                    amount=item_amount
                )
                self.db.add(receipt_item)
                
                # Actualizar balance y status de la CxC
                new_balance = receivable_balance - item_amount
                if new_balance <= 0:
                    new_status = AccountsReceivableStatus.PAID
                    new_balance = Decimal('0')
                elif new_balance > 0 and new_balance < receivable.total_amount:
                    new_status = AccountsReceivableStatus.PARTIAL
                else:
                    new_status = AccountsReceivableStatus.PENDING
                
                await self.db.execute(
                    update(AccountReceivable)
                    .where(AccountReceivable.id == receivable.id)
                    .values(balance=new_balance, status=new_status)
                )
        
        # Crear el método de pago con payment_form_id = 1
        payment_method = PaymentReceiptMethod(
            receipt_id=payment_receipt.id,
            amount=amount_to_apply,
            payment_form_id=1
        )
        self.db.add(payment_method)
        
        await self.db.commit()


