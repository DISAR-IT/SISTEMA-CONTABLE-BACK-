from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, update, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    AccountReceivable, AccountsReceivableStatus,
    Client, Invoice, SalesNote, ClientBankAccount
)
from app.schemas.receivables import (
    AccountReceivableCreate, AccountReceivableUpdate, ReceivablesReportSearch
)
from app.schemas.common import PaginationParams


class ReceivablesService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_next_receipt_number(self, company_id: int) -> str:
        result = await self.db.execute(
            select(AccountReceivable)
            .where(AccountReceivable.company_id == company_id)
            .order_by(AccountReceivable.id.desc())
            .limit(1)
        )
        last_rec = result.scalar_one_or_none()
        
        if not last_rec or not last_rec.receipt_number:
            return "000000001"
            
        try:
            last_num_str = str(last_rec.receipt_number)
            digits = "".join(ch for ch in last_num_str if ch.isdigit())
            last_seq = int(digits[-9:]) if digits else 0
            next_seq = str(last_seq + 1).zfill(9)
            return next_seq
        except Exception:
            return "000000001"

    async def get_account_receivable_by_id(self, receivable_id: int, company_id: int) -> Optional[AccountReceivable]:
        res = await self.db.execute(
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
                selectinload(AccountReceivable.journal_entry),
            )
            .where(AccountReceivable.id == receivable_id, AccountReceivable.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def get_accounts_receivable(
        self, 
        company_id: int, 
        client_id: Optional[int] = None, 
        status: Optional[AccountsReceivableStatus] = None, 
        page: int = 1, 
        size: int = 10, 
        invoice_id: Optional[int] = None,
        sales_note_id: Optional[int] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[AccountReceivable], int]:
        from app.models import Invoice, PaymentReceiptItem, PaymentReceipt
        
        q = (
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
                selectinload(AccountReceivable.journal_entry),
            )
            .where(AccountReceivable.company_id == company_id)
            .order_by(AccountReceivable.date_due.asc(), AccountReceivable.id.asc())
        )
        if client_id:
            q = q.where(AccountReceivable.client_id == client_id)
        if status:
            q = q.where(AccountReceivable.status == status)
        if invoice_id:
            q = q.where(AccountReceivable.invoice_id == invoice_id)
        if sales_note_id:
            q = q.where(AccountReceivable.sales_note_id == sales_note_id)
        # Filtro por fechas (fecha de emisión)
        if fecha_desde:
            q = q.where(AccountReceivable.date_issue >= fecha_desde)
        if fecha_hasta:
            q = q.where(AccountReceivable.date_issue <= fecha_hasta)
            
        if point_emission_id:
            q = q.where(AccountReceivable.point_emission_id == point_emission_id)
            
        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def list_by_invoice(self, company_id: int, invoice_id: int) -> List[AccountReceivable]:
        res = await self.db.execute(
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
            )
            .where(AccountReceivable.company_id == company_id, AccountReceivable.invoice_id == invoice_id)
            .order_by(AccountReceivable.id.asc())
        )
        return res.scalars().all()

    async def list_by_sales_note(self, company_id: int, sales_note_id: int) -> List[AccountReceivable]:
        res = await self.db.execute(
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
            )
            .where(AccountReceivable.company_id == company_id, AccountReceivable.sales_note_id == sales_note_id)
            .order_by(AccountReceivable.id.asc())
        )
        return res.scalars().all()

    async def create_account_receivable(self, company_id: int, data: AccountReceivableCreate, point_emission_id: Optional[int] = None) -> AccountReceivable:
        # Validate client and optional links
        client = await self.db.scalar(select(Client).where(Client.id == data.client_id, Client.company_id == company_id))
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        inferred_point_emission_id: Optional[int] = None
        if data.invoice_id:
            inv = await self.db.scalar(select(Invoice).where(Invoice.id == data.invoice_id, Invoice.company_id == company_id))
            if not inv:
                raise NotFoundException("Factura no encontrada")
            # Inferir punto de emisión desde la factura si no viene explícito
            inferred_point_emission_id = getattr(inv, "point_emission_id", None) or getattr(inv, "establishment_id", None)
        if data.sales_note_id:
            sn = await self.db.scalar(select(SalesNote).where(SalesNote.id == data.sales_note_id, SalesNote.company_id == company_id))
            if not sn:
                raise NotFoundException("Nota de venta no encontrada")
            # Inferir punto de emisión desde la nota de venta si no viene explícito
            inferred_point_emission_id = getattr(sn, "point_emission_id", None) or getattr(sn, "establishment_id", None)

        # Prioridad: parámetro explícito > body.point_emission_id (si se agrega al schema) > inferido por vínculo
        final_point_emission_id = point_emission_id or getattr(data, "point_emission_id", None) or inferred_point_emission_id

        receipt_number = await self._get_next_receipt_number(company_id)

        receivable = AccountReceivable(
            company_id=company_id,
            point_emission_id=final_point_emission_id,
            receipt_number=receipt_number,
            client_id=data.client_id,
            invoice_id=data.invoice_id,
            sales_note_id=data.sales_note_id,
            date_issue=data.date_issue,
            date_due=data.date_due,
            total_amount=data.total_amount,
            balance=data.balance,
            status=data.status or AccountsReceivableStatus.PENDING,
            currency=data.currency or "USD",
        )
        self.db.add(receivable)
        await self.db.commit()
        return await self.get_account_receivable_by_id(receivable.id, company_id)

    async def update_account_receivable(self, receivable_id: int, company_id: int, data: AccountReceivableUpdate) -> AccountReceivable:
        rec = await self.get_account_receivable_by_id(receivable_id, company_id)
        if not rec:
            raise NotFoundException("Cuenta por cobrar no encontrada")
        values = data.model_dump(exclude_unset=True)
        if values:
            await self.db.execute(update(AccountReceivable).where(AccountReceivable.id == receivable_id, AccountReceivable.company_id == company_id).values(**values))
            await self.db.commit()
        return await self.get_account_receivable_by_id(receivable_id, company_id)

    async def update_installment_schedule(self, company_id: int, invoice_id: int, installments: List[dict]) -> List[AccountReceivable]:
        """Actualiza fechas y montos de cuotas de una factura.
        - Valida que la suma de montos sea igual al total de la factura.
        Requiere que installments sea lista de dicts: {id, date_due, amount}
        """
        # Cargar factura y cuotas existentes
        inv = await self.db.scalar(select(Invoice).where(Invoice.id == invoice_id, Invoice.company_id == company_id))
        if not inv:
            raise NotFoundException("Factura no encontrada")
        existing: List[AccountReceivable] = await self.list_by_invoice(company_id, invoice_id)
        if not existing:
            raise NotFoundException("No hay cuotas registradas para esta factura")
        # Mapas auxiliares
        id_to_rec = {r.id: r for r in existing}
        # Validar ids
        update_ids = {int(it['id']) for it in installments}
        unknown = update_ids.difference(id_to_rec.keys())
        if unknown:
            raise ConflictException(f"Existen cuotas desconocidas: {sorted(list(unknown))}")
        # Validar montos y acumular total
        from decimal import Decimal
        new_total = Decimal('0')
        for it in installments:
            amount = Decimal(str(it['amount']))
            new_total += amount
        if new_total != Decimal(str(inv.total_amount)):
            raise ConflictException("La suma de las cuotas debe ser igual al total de la factura")
        # Aplicar cambios
        for it in installments:
            rec = id_to_rec[int(it['id'])]
            amount = Decimal(str(it['amount']))
            due = it['date_due']
            # Recalcular balance = nuevo total (sin considerar pagos previos)
            new_balance = amount
            await self.db.execute(
                update(AccountReceivable)
                .where(AccountReceivable.id == rec.id, AccountReceivable.company_id == company_id)
                .values(total_amount=amount, balance=new_balance, date_due=due)
            )
        await self.db.commit()
        # Devolver cuotas actualizadas
        return await self.list_by_invoice(company_id, invoice_id)

    async def update_sales_note_installment_schedule(self, company_id: int, sales_note_id: int, installments: List[dict]) -> List[AccountReceivable]:
        """Actualiza fechas y montos de cuotas de una nota de venta.
        - Valida que la suma de montos sea igual al total de la nota de venta.
        Requiere que installments sea lista de dicts: {id, date_due, amount}
        """
        # Cargar nota de venta y cuotas existentes
        sn = await self.db.scalar(select(SalesNote).where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id))
        if not sn:
            raise NotFoundException("Nota de venta no encontrada")
        existing: List[AccountReceivable] = await self.list_by_sales_note(company_id, sales_note_id)
        if not existing:
            raise NotFoundException("No hay cuotas registradas para esta nota de venta")
        # Mapas auxiliares
        id_to_rec = {r.id: r for r in existing}
        # Validar ids
        update_ids = {int(it['id']) for it in installments}
        unknown = update_ids.difference(id_to_rec.keys())
        if unknown:
            raise ConflictException(f"Existen cuotas desconocidas: {sorted(list(unknown))}")
        # Validar montos y acumular total
        from decimal import Decimal
        new_total = Decimal('0')
        for it in installments:
            amount = Decimal(str(it['amount']))
            new_total += amount
        if new_total != Decimal(str(sn.total_amount)):
            raise ConflictException("La suma de las cuotas debe ser igual al total de la nota de venta")
        # Aplicar cambios
        for it in installments:
            rec = id_to_rec[int(it['id'])]
            amount = Decimal(str(it['amount']))
            due = it['date_due']
            # Recalcular balance = nuevo total (sin considerar pagos previos)
            new_balance = amount
            await self.db.execute(
                update(AccountReceivable)
                .where(AccountReceivable.id == rec.id, AccountReceivable.company_id == company_id)
                .values(total_amount=amount, balance=new_balance, date_due=due)
            )
        await self.db.commit()
        # Devolver cuotas actualizadas
        return await self.list_by_sales_note(company_id, sales_note_id)

    async def get_client_account_statement(
        self,
        company_id: int,
        client_id: int,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        only_pending: bool = False
    ) -> List[AccountReceivable]:
        """Obtiene todas las cuentas por cobrar de un cliente, con filtros opcionales.
        Retorna todas las cuotas para que el endpoint las agrupe por factura.
        """
        from app.models import Invoice
        
        q = (
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
                selectinload(AccountReceivable.journal_entry),
            )
            .where(
                AccountReceivable.company_id == company_id,
                AccountReceivable.client_id == client_id
            )
        )
        
        # Filtro por fechas (fecha de emisión)
        if fecha_desde:
            q = q.where(AccountReceivable.date_issue >= fecha_desde)
        if fecha_hasta:
            q = q.where(AccountReceivable.date_issue <= fecha_hasta)
        
        # Filtro por pendientes (solo las que tienen balance > 0)
        from app.models.invoice import InvoiceStatus
        
        # Excluir siempre las canceladas tanto de CxC como de facturas
        q = q.where(
            AccountReceivable.status != AccountsReceivableStatus.CANCELLED,
            AccountReceivable.invoice.has(Invoice.status != InvoiceStatus.CANCELLED)
        )
        
        if only_pending:
            q = q.where(
                AccountReceivable.balance > 0,
                AccountReceivable.status != AccountsReceivableStatus.PAID
            )
        
        q = q.order_by(AccountReceivable.date_issue.desc(), AccountReceivable.invoice_id.asc(), AccountReceivable.id.asc())
        
        res = await self.db.execute(q)
        return res.scalars().all()

    async def get_grouped_receivables(
        self,
        company_id: int,
        client_id: Optional[int] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        status: Optional[AccountsReceivableStatus] = None,
        point_emission_id: Optional[int] = None
    ) -> List[dict]:
        """Obtiene cuentas por cobrar agrupadas por factura, nota de venta o de forma individual."""
        from decimal import Decimal
        from collections import defaultdict
        from app.models.invoice import InvoiceStatus
        
        q = (
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client).selectinload(Client.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.category),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
            )
            .where(AccountReceivable.company_id == company_id)
        )
        
        if client_id:
            q = q.where(AccountReceivable.client_id == client_id)
        if fecha_desde:
            q = q.where(AccountReceivable.date_issue >= fecha_desde)
        if fecha_hasta:
            q = q.where(AccountReceivable.date_issue <= fecha_hasta)
        if status:
            q = q.where(AccountReceivable.status == status)
        if point_emission_id:
            q = q.where(AccountReceivable.point_emission_id == point_emission_id)
            
        # Siempre excluir las canceladas
        q = q.where(AccountReceivable.status != AccountsReceivableStatus.CANCELLED)
        
        res = await self.db.execute(q)
        receivables = res.scalars().all()
        
        # Agrupar
        grouped = defaultdict(list)
        for rec in receivables:
            if rec.invoice_id:
                key = f"inv_{rec.invoice_id}"
            elif rec.sales_note_id:
                key = f"sn_{rec.sales_note_id}"
            else:
                key = f"man_{rec.id}"
            grouped[key].append(rec)
            
        result = []
        for key, installments in grouped.items():
            installments.sort(key=lambda x: x.date_due or date.max)
            first = installments[0]
            
            total_amount = sum(Decimal(str(inst.total_amount)) for inst in installments)
            total_balance = sum(Decimal(str(inst.balance or 0)) for inst in installments)
            
            paid_count = sum(1 for inst in installments if inst.status == AccountsReceivableStatus.PAID or Decimal(str(inst.balance or 0)) == 0)
            pending_count = len(installments) - paid_count
            
            # Próxima fecha de vencimiento pendiente
            next_due = None
            for inst in installments:
                if Decimal(str(inst.balance or 0)) > 0:
                    next_due = inst.date_due
                    break
            
            rec_type = "INVOICE" if first.invoice_id else "SALES_NOTE" if first.sales_note_id else "MANUAL"
            
            grouped_data = {
                "invoice_id": first.invoice_id,
                "sales_note_id": first.sales_note_id,
                "receivable_id": first.id if rec_type == "MANUAL" else None,
                "date_issue": first.date_issue,
                "date_due": next_due or installments[-1].date_due,
                "total_amount": total_amount,
                "total_balance": total_balance,
                "currency": first.currency or "USD",
                "total_installments": len(installments),
                "paid_installments": paid_count,
                "pending_installments": pending_count,
                "installment_progress": f"{paid_count}/{len(installments)}",
                "type": rec_type,
                "client": {
                    "id": first.client.id,
                    "full_name": first.client.full_name,
                    "business_name": first.client.business_name,
                    "identification": first.client.identification,
                } if first.client else None,
                "invoice": {
                    "id": first.invoice.id,
                    "invoice_number": first.invoice.invoice_number,
                    "category": getattr(first.invoice.category, "name", None) if getattr(first.invoice, "category", None) else None,
                    "client_bank_account": ({
                        "account_number": getattr(first.invoice.client_bank_account, "account_number", None),
                        "account_type": getattr(first.invoice.client_bank_account, "account_type", None),
                        "bank_name": (
                            getattr(first.invoice.client_bank_account.bank, "name", None) 
                            if getattr(first.invoice.client_bank_account, "bank", None) 
                            else None
                        )
                    } if getattr(first.invoice, "client_bank_account", None) else None),
                } if first.invoice else None,
                "sales_note": {
                    "id": first.sales_note.id,
                    "sales_note_number": first.sales_note.sales_note_number,
                } if first.sales_note else None,
                "installments": [
                    {
                        "id": inst.id,
                        "date_due": inst.date_due,
                        "total_amount": inst.total_amount,
                        "balance": inst.balance,
                        "status": inst.status
                    } for inst in installments
                ]
            }
            result.append(grouped_data)
            
        # Ordenar por fecha de emisión descendente
        result.sort(key=lambda x: x["date_issue"], reverse=True)
        return result

    async def get_receivables_report(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: ReceivablesReportSearch,
        fecha_corte: Optional[date] = None
    ) -> Tuple[List[dict], int]:
        """Genera el reporte detallado de cuentas por cobrar agrupado por documento."""
        from decimal import Decimal
        from collections import defaultdict
        from app.models.invoice import InvoiceStatus
        from app.models.sales_note import SalesNoteStatus
        
        if not fecha_corte:
            fecha_corte = date.today()
            
        q = (
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client),
                selectinload(AccountReceivable.invoice).selectinload(Invoice.seller),
                selectinload(AccountReceivable.sales_note).selectinload(SalesNote.seller),
            )
            .where(AccountReceivable.company_id == company_id)
        )
        
        if search_params.client_id:
            q = q.where(AccountReceivable.client_id == search_params.client_id)
        
        if search_params.issue_date_from:
            q = q.where(AccountReceivable.date_issue >= search_params.issue_date_from)
        
        if search_params.issue_date_to:
            q = q.where(AccountReceivable.date_issue <= search_params.issue_date_to)
            
        res = await self.db.execute(q)
        receivables = res.scalars().all()
        
        # Agrupar
        grouped = defaultdict(list)
        for rec in receivables:
            # Documento activo? 
            if rec.invoice:
                if rec.invoice.status == InvoiceStatus.CANCELLED:
                    continue
                if search_params.vendor_id and rec.invoice.seller_id != search_params.vendor_id:
                    continue
            elif rec.sales_note:
                if rec.sales_note.status == SalesNoteStatus.CANCELLED:
                    continue
                if search_params.vendor_id and rec.sales_note.seller_id != search_params.vendor_id:
                    continue
            elif search_params.vendor_id:
                # Si es manual y buscamos por vendedor, lo excluimos ya que no tiene vendedor
                continue
                    
            if rec.invoice_id:
                key = f"inv_{rec.invoice_id}"
            elif rec.sales_note_id:
                key = f"sn_{rec.sales_note_id}"
            else:
                key = f"man_{rec.id}"
            grouped[key].append(rec)
            
        result = []
        for key, installments in grouped.items():
            installments.sort(key=lambda x: x.date_due or date.max)
            first = installments[0]
            
            total_amount = Decimal('0')
            total_balance = Decimal('0')
            paid_amount = Decimal('0')
            overdue_installments = 0
            collected_installments = 0
            oldest_unpaid_due_date = None
            
            for inst in installments:
                inst_total = Decimal(str(inst.total_amount))
                inst_balance = Decimal(str(inst.balance or 0))
                
                total_amount += inst_total
                total_balance += inst_balance
                paid_amount += (inst_total - inst_balance)
                
                if inst_balance == 0 or inst.status == AccountsReceivableStatus.PAID:
                    collected_installments += 1
                else:
                    if inst.date_due < fecha_corte:
                        overdue_installments += 1
                        if oldest_unpaid_due_date is None or inst.date_due < oldest_unpaid_due_date:
                            oldest_unpaid_due_date = inst.date_due
            
            if search_params.only_with_balance and total_balance <= 0:
                continue
                
            overdue_days = 0
            if oldest_unpaid_due_date:
                overdue_days = (fecha_corte - oldest_unpaid_due_date).days
            
            doc_id = first.invoice_id or first.sales_note_id or first.id
            doc_type = "FAC" if first.invoice_id else "NV" if first.sales_note_id else "CXC"
            doc_number = ""
            if first.invoice:
                doc_number = first.invoice.invoice_number
            elif first.sales_note:
                doc_number = first.sales_note.sales_note_number
            else:
                doc_number = first.receipt_number or f"MAN-{first.id}"
            
            # Filtro por búsqueda (nombre de cliente o número de documento)
            if search_params.search:
                search_term = search_params.search.lower()
                client_name = (first.client.full_name or "").lower() if first.client else ""
                if search_term not in client_name and search_term not in doc_number.lower():
                    continue

            vendor = first.invoice.seller if first.invoice else first.sales_note.seller if first.sales_note else None
            
            # Obtener teléfono y correo del cliente (de los JSON fields o legacy)
            client_mobile = ""
            client_email = ""
            if first.client:
                client_mobile = first.client.phone or ""
                if first.client.phones and isinstance(first.client.phones, list) and len(first.client.phones) > 0:
                    client_mobile = str(first.client.phones[0])
                
                client_email = first.client.email or ""
                if first.client.emails and isinstance(first.client.emails, list) and len(first.client.emails) > 0:
                    client_email = str(first.client.emails[0])

            report_item = {
                "client_id": first.client.id if first.client else 0,
                "identification": first.client.identification if first.client else "",
                "client_name": first.client.full_name if first.client else "Consumidor Final",
                "document_id": doc_id,
                "document_type": doc_type,
                "document_number": doc_number,
                "credit_number": first.invoice.credit_number if first.invoice else None,
                "date_issue": first.date_issue,
                "date_due": installments[-1].date_due,
                "total_amount": total_amount,
                "installments_count": len(installments),
                "paid_amount": paid_amount,
                "remaining_balance": total_balance,
                "collected_installments": collected_installments,
                "overdue_installments": overdue_installments,
                "overdue_days": overdue_days,
                "client_mobile": client_mobile,
                "client_email": client_email,
                "vendor_id": vendor.id if vendor else None,
                "vendor_name": vendor.full_name if vendor else None,
                "installment_value": installments[0].total_amount 
            }
            result.append(report_item)
            
        # Ordenamiento
        if search_params.sort_by:
            reverse = search_params.sort_order == "desc"
            sort_key = search_params.sort_by
            # Intentar ordenar por la clave proporcionada, si existe en el diccionario
            result.sort(key=lambda x: x.get(sort_key, ""), reverse=reverse)
        else:
            # Orden por defecto por nombre de cliente
            result.sort(key=lambda x: x["client_name"])
        
        # Paginación manual en la lista resultante
        total_count = len(result)
        start = (pagination.page - 1) * pagination.size
        end = start + pagination.size
        paginated_result = result[start:end]
        
        return paginated_result, total_count
