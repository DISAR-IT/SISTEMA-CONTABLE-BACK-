from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from sqlalchemy.orm import selectinload
from datetime import date
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.supplier_credit_note import SupplierCreditNote, SupplierCreditNoteItem
from app.models.invoice import InvoiceStatus
from app.models.purchase import Purchase, PurchaseStatus
from app.models.supplier import Supplier
from app.models.establishment import Establishment
from app.models.payables import AccountPayable, AccountsPayableStatus
from app.models.bill_payment import BillPayment, BillPaymentItem, BillPaymentMethod
from app.schemas.supplier_credit_note import SupplierCreditNoteCreate, SupplierCreditNoteUpdate, SupplierCreditNoteStatusUpdate
from app.schemas.common import PaginationParams


class SupplierCreditNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, credit_note_id: int, company_id: int) -> Optional[SupplierCreditNote]:
        result = await self.db.execute(
            select(SupplierCreditNote)
            .options(
                selectinload(SupplierCreditNote.created_by_user),
                selectinload(SupplierCreditNote.items).selectinload(SupplierCreditNoteItem.product),
                selectinload(SupplierCreditNote.items).selectinload(SupplierCreditNoteItem.service),
                selectinload(SupplierCreditNote.purchase).selectinload(Purchase.supplier),
                selectinload(SupplierCreditNote.supplier),
                selectinload(SupplierCreditNote.items)
            )
            .where(SupplierCreditNote.id == credit_note_id, SupplierCreditNote.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_list(self, company_id: int, pagination: PaginationParams, supplier_id: Optional[int] = None) -> tuple[List[SupplierCreditNote], int]:
        query = select(SupplierCreditNote).options(
            selectinload(SupplierCreditNote.created_by_user),
            selectinload(SupplierCreditNote.items).selectinload(SupplierCreditNoteItem.product),
            selectinload(SupplierCreditNote.items).selectinload(SupplierCreditNoteItem.service),
            selectinload(SupplierCreditNote.purchase),
            selectinload(SupplierCreditNote.supplier)
        ).where(SupplierCreditNote.company_id == company_id)

        if supplier_id:
            query = query.where(SupplierCreditNote.supplier_id == supplier_id)

        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where(
                (SupplierCreditNote.credit_note_number.ilike(search_term)) | 
                (SupplierCreditNote.notes.ilike(search_term))
            )

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        query = query.order_by(SupplierCreditNote.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, data: SupplierCreditNoteCreate, company_id: int, user_id: int, establishment_id: int) -> SupplierCreditNote:
        # Validar documento origen
        purchase_result = await self.db.execute(
            select(Purchase).where(Purchase.id == data.document.id, Purchase.company_id == company_id)
        )
        purchase = purchase_result.scalar_one_or_none()
        if not purchase:
            raise NotFoundException("Compra origen no encontrada")

        # Validar supplier
        supplier_id = purchase.supplier_id
        if not supplier_id:
             raise NotFoundException("La compra no tiene proveedor asociado")

        # Número de nota de crédito
        credit_note_number = data.supplier_credit_note_number
        if not credit_note_number or credit_note_number == "000-000-000000000":
            # Generar secuencial interno
            estabilishment = await self.db.execute(select(Establishment).where(Establishment.id == establishment_id))
            estabilishment = estabilishment.scalar_one_or_none()
            
            estab_code = getattr(estabilishment, "code", "001")
            pto_emi = getattr(estabilishment, "point_emission", "001")
            prefix = f"{estab_code}-{pto_emi}-"
            
            # Buscar último secuencial
            last_cn = await self.db.execute(
                select(SupplierCreditNote.credit_note_number)
                .where(
                    SupplierCreditNote.company_id == company_id,
                    SupplierCreditNote.credit_note_number.like(f"{prefix}%")
                )
                .order_by(SupplierCreditNote.credit_note_number.desc())
                .limit(1)
            )
            last_number_str = last_cn.scalar_one_or_none()
            
            new_seq = 1
            if last_number_str:
                parts = last_number_str.split('-')
                if len(parts) == 3 and parts[2].isdigit():
                    new_seq = int(parts[2]) + 1
            
            credit_note_number = f"{prefix}{str(new_seq).zfill(9)}"

        # Preparar payload
        payload = data.model_dump(exclude={'items', 'document'})
        
        # Campos del modelo
        model_fields = {
            'company_id': company_id,
            'created_by_user_id': user_id,
            'point_emission_id': establishment_id, # Asumimos el establecimiento actual como punto de registro
            'credit_note_number': credit_note_number,
            'document_type': "purchase",
            'purchase_id': purchase.id,
            'supplier_id': supplier_id,
            'tipo_nc': payload.get('tipo_nc'),
            'issue_date': payload.get('issue_date'),
            'due_date': payload.get('due_date') or payload.get('issue_date'),
            'payment_date': payload.get('payment_date'),
            'notes': payload.get('notes'),
            'terms_conditions': payload.get('terms_conditions'),
            'no_authorization': payload.get('no_authorization'),
            'reason': payload.get('reason'),
            'status': InvoiceStatus.SENT.value if isinstance(payload.get('status'), InvoiceStatus) else (payload.get('status') or InvoiceStatus.SENT.value),
            'payment_method': payload.get('payment_method'),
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
            'total_amount': payload.get('total_amount', 0)
        }
        
        # Enum handling
        if model_fields['payment_method'] and isinstance(model_fields['payment_method'], str):
            try:
                from app.models.common import PaymentMethod
                model_fields['payment_method'] = PaymentMethod(model_fields['payment_method'].lower())
            except (ValueError, AttributeError):
                model_fields['payment_method'] = None

        credit_note = SupplierCreditNote(**model_fields)
        self.db.add(credit_note)
        await self.db.flush()

        # Crear items
        for item in data.items:
            cn_item = SupplierCreditNoteItem(
                supplier_credit_note_id=credit_note.id,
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
        
        # Disparar tarea de firma si el estado es SENT
        from app.services.supplier_credit_note_external_signing import spawn_sign_supplier_credit_note_task
        spawn_sign_supplier_credit_note_task(credit_note_id=created.id, company_id=company_id, environment="1")
        
        # Verificar descuento para crear BillPayment
        if data.reason and data.document and data.document.id:
            reason_lower = data.reason.lower()
            if "descuento" in reason_lower:
                await self._create_bill_payment_for_discount(
                    credit_note=created,
                    company_id=company_id,
                    purchase_id=purchase.id,
                    reason=data.reason
                )
        
        return created

    async def update(self, credit_note_id: int, company_id: int, data: SupplierCreditNoteUpdate) -> SupplierCreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        
        update_data = data.model_dump(exclude_unset=True)
        
        # Handle manual number update
        if 'supplier_credit_note_number' in update_data:
             update_data['credit_note_number'] = update_data.pop('supplier_credit_note_number')

        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
            
        if update_data:
            await self.db.execute(
                update(SupplierCreditNote)
                .where(SupplierCreditNote.id == credit_note_id, SupplierCreditNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(cn)
        return cn

    async def update_status(self, credit_note_id: int, company_id: int, data: SupplierCreditNoteStatusUpdate) -> SupplierCreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        
        old_status = cn.status.value if hasattr(cn.status, 'value') else str(cn.status)
        new_status = data.status.value if hasattr(data.status, 'value') else str(data.status) if data.status else None
        
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(SupplierCreditNote)
                .where(SupplierCreditNote.id == credit_note_id, SupplierCreditNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(cn)
        
        # Disparar firma si pasa a SENT
        if old_status == InvoiceStatus.DRAFT.value and new_status == InvoiceStatus.SENT.value:
            from app.services.supplier_credit_note_external_signing import spawn_sign_supplier_credit_note_task
            spawn_sign_supplier_credit_note_task(credit_note_id=credit_note_id, company_id=company_id, environment="1")
        
        return cn

    async def delete(self, credit_note_id: int, company_id: int) -> bool:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        
        await self.db.delete(cn)
        await self.db.commit()
        return True

    async def cancel(self, credit_note_id: int, company_id: int) -> SupplierCreditNote:
        cn = await self.get_by_id(credit_note_id, company_id)
        if not cn:
            raise NotFoundException("Nota de crédito no encontrada")
        if cn.status == InvoiceStatus.CANCELLED:
            raise ConflictException("La nota de crédito ya está cancelada")
        await self.db.execute(
            update(SupplierCreditNote)
            .where(SupplierCreditNote.id == credit_note_id, SupplierCreditNote.company_id == company_id)
            .values(status=InvoiceStatus.CANCELLED.value)
        )
        await self.db.commit()
        await self.db.refresh(cn)
        return cn

    async def _create_bill_payment_for_discount(
        self,
        credit_note: SupplierCreditNote,
        company_id: int,
        purchase_id: int,
        reason: str
    ):
        """Crea automáticamente un bill_payment (pago a proveedor) cuando se detecta 'descuento' en el reason"""
        from decimal import Decimal
        
        # Buscar Cuentas por Pagar asociadas a la Compra
        payables_result = await self.db.execute(
            select(AccountPayable)
            .where(
                AccountPayable.purchase_id == purchase_id,
                AccountPayable.company_id == company_id
            )
        )
        payables = payables_result.scalars().all()
        
        if not payables:
            return
        
        supplier_id = payables[0].supplier_id
        
        # Calcular total disponible
        total_available = sum(Decimal(str(p.balance)) for p in payables if p.balance and p.balance > 0)
        
        if total_available == 0:
            return
        
        # Monto de la nota de crédito
        receipt_amount = Decimal(str(credit_note.total_amount))
        amount_to_apply = min(receipt_amount, total_available)
        
        # Crear BillPayment
        bill_payment = BillPayment(
            company_id=company_id,
            supplier_id=supplier_id,
            date=credit_note.issue_date,
            description=f"N/C - {credit_note.credit_note_number} - {reason}",
            total_amount=amount_to_apply
        )
        self.db.add(bill_payment)
        await self.db.flush()
        
        # Distribuir
        payables_with_balance = [p for p in payables if p.balance and Decimal(str(p.balance)) > 0]
        
        if not payables_with_balance:
            await self.db.delete(bill_payment)
            await self.db.commit()
            return
            
        remaining_amount = amount_to_apply
        for i, payable in enumerate(payables_with_balance):
            payable_balance = Decimal(str(payable.balance))
            
            if i == len(payables_with_balance) - 1:
                item_amount = remaining_amount
            else:
                proportion = payable_balance / total_available
                item_amount = (amount_to_apply * proportion).quantize(Decimal('0.01'))
                remaining_amount -= item_amount
            
            item_amount = min(item_amount, payable_balance)
            
            if item_amount > 0:
                payment_item = BillPaymentItem(
                    bill_payment_id=bill_payment.id,
                    accounts_payable_id=payable.id,
                    amount=item_amount
                )
                self.db.add(payment_item)
                
                # Update payable balance
                new_balance = payable_balance - item_amount
                if new_balance <= 0:
                    new_status = AccountsPayableStatus.PAID
                    new_balance = Decimal('0')
                elif new_balance > 0 and new_balance < payable.total_amount:
                    new_status = AccountsPayableStatus.PARTIAL
                else:
                    new_status = AccountsPayableStatus.PENDING # Should not happen if balance reduced
                
                await self.db.execute(
                    update(AccountPayable)
                    .where(AccountPayable.id == payable.id)
                    .values(balance=new_balance, status=new_status)
                )

        # Crear Payment Method (Forma "1" Sin utilizacion del sistema financiero, o None)
        # Usamos payment_form_id=1 por convención si existe, o dejamos null
        # Buscamos payment_form 1 si existe? O simplemente asumimos que es "Credit Note Application"
        # En la BD payment_form_id es nullable
        payment_method = BillPaymentMethod(
            bill_payment_id=bill_payment.id,
            amount=amount_to_apply,
            payment_form_id=1 
        )
        self.db.add(payment_method)
        
        await self.db.commit()
