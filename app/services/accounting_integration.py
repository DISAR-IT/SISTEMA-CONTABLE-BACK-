from decimal import Decimal
from typing import Optional
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.exceptions import NotFoundException
from app.models.invoice import Invoice
from app.models.accounting import JournalEntry, JournalLine, JournalOrigin, Account


class AccountingIntegrationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_journal_from_invoice(self, invoice_id: int, company_id: int, user_id: int) -> JournalEntry:
        invoice_result = await self.db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.company_id == company_id)
        )
        invoice = invoice_result.scalar_one_or_none()
        if not invoice:
            raise NotFoundException("Factura no encontrada")

        # Si ya tiene journal, retornar existente
        if getattr(invoice, 'journal_id', None):
            existing = await self.db.execute(
                select(JournalEntry).where(JournalEntry.id == invoice.journal_id, JournalEntry.company_id == company_id)
            )
            return existing.scalar_one()

        # Identificar cuentas principales (placeholder: por ahora se asume códigos estándar)
        # En producción, estas podrían venir de configuración de compañía
        accounts_map = await self._get_required_accounts(company_id)

        total_iva = (invoice.iva_amount_15 or 0) + (invoice.iva_amount_5 or 0)
        subtotal = (invoice.subtotal_15 or 0) + (invoice.subtotal_5 or 0) + (invoice.subtotal_0 or 0) + (invoice.subtotal_objeto or 0) + (invoice.subtotal_exento or 0)
        total = (invoice.total_amount or 0)

        # Asiento de venta típico:
        #   Debit: Cliente (total)
        #   Credit: Ingresos (subtotal)
        #   Credit: IVA ventas (IVA)

        lines = [
            {"account_id": accounts_map["accounts_receivable"], "description": f"Factura {invoice.invoice_number}", "debit": total, "credit": Decimal('0')},
            {"account_id": accounts_map["revenue"], "description": "Ingresos por ventas", "debit": Decimal('0'), "credit": subtotal},
        ]
        if Decimal(str(total_iva)) > 0:
            lines.append({"account_id": accounts_map["iva_output"], "description": "IVA ventas", "debit": Decimal('0'), "credit": total_iva})

        total_debit = sum(Decimal(str(l["debit"])) for l in lines)
        total_credit = sum(Decimal(str(l["credit"])) for l in lines)

        journal = JournalEntry(
            company_id=company_id,
            date=invoice.issue_date or date.today(),
            description=f"Asiento por factura {invoice.invoice_number}",
            reference_id=invoice.id,
            origin=JournalOrigin.SALE,
            total_debit=total_debit,
            total_credit=total_credit,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()

        for l in lines:
            self.db.add(JournalLine(
                journal_id=journal.id,
                account_id=l["account_id"],
                description=l.get("description"),
                debit=l["debit"],
                credit=l["credit"],
            ))

        # Enlazar con factura
        await self.db.execute(
            update(Invoice).where(Invoice.id == invoice.id).values(journal_id=journal.id)
        )

        await self.db.commit()
        return journal

    async def _get_required_accounts(self, company_id: int) -> dict:
        # Busca cuentas por códigos sugeridos. En una versión más robusta,
        # esto vendría de configuración de la empresa.
        codes_needed = {
            "accounts_receivable": "1.1.01.01",  # Caja/Cuentas por cobrar según catálogo
            "revenue": "4.1.01.01",
            "iva_output": "2.1.03.01",  # IVA por pagar (ventas)
        }
        result = {}
        for key, code in codes_needed.items():
            row = await self.db.execute(select(Account).where(Account.company_id == company_id, Account.code == code))
            acc = row.scalar_one_or_none()
            if not acc:
                raise NotFoundException(f"Cuenta requerida no encontrada: {code}")
            result[key] = acc.id
        return result


