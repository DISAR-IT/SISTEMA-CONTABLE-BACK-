from decimal import Decimal
from typing import Optional
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.exceptions import NotFoundException
from app.models.invoice import Invoice
from app.models.purchase import Purchase
from app.models.sales_note import SalesNote
from app.models.accounting import JournalEntry, JournalLine, JournalOrigin, Account
from app.models.payroll import Payroll, PayrollStatus
from app.models.fixed_assets import FixedAsset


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

    async def create_journal_from_sales_note(self, sales_note_id: int, company_id: int, user_id: int) -> JournalEntry:
        sales_note_result = await self.db.execute(
            select(SalesNote).where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
        )
        sales_note = sales_note_result.scalar_one_or_none()
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")

        # Si ya tiene journal, retornar existente
        if getattr(sales_note, 'journal_id', None):
            existing = await self.db.execute(
                select(JournalEntry).where(JournalEntry.id == sales_note.journal_id, JournalEntry.company_id == company_id)
            )
            return existing.scalar_one()

        # Identificar cuentas principales (placeholder: por ahora se asume códigos estándar)
        # En producción, estas podrían venir de configuración de compañía
        accounts_map = await self._get_required_accounts(company_id)

        total_iva = (sales_note.iva_amount_15 or 0) + (sales_note.iva_amount_5 or 0)
        subtotal = (sales_note.subtotal_15 or 0) + (sales_note.subtotal_5 or 0) + (sales_note.subtotal_0 or 0) + (sales_note.subtotal_objeto or 0) + (sales_note.subtotal_exento or 0)
        total = (sales_note.total_amount or 0)

        # Asiento de venta típico:
        #   Debit: Cliente (total)
        #   Credit: Ingresos (subtotal)
        #   Credit: IVA ventas (IVA)

        lines = [
            {"account_id": accounts_map["accounts_receivable"], "description": f"Nota de venta {sales_note.sales_note_number}", "debit": total, "credit": Decimal('0')},
            {"account_id": accounts_map["revenue"], "description": "Ingresos por ventas", "debit": Decimal('0'), "credit": subtotal},
        ]
        if Decimal(str(total_iva)) > 0:
            lines.append({"account_id": accounts_map["iva_output"], "description": "IVA ventas", "debit": Decimal('0'), "credit": total_iva})

        total_debit = sum(Decimal(str(l["debit"])) for l in lines)
        total_credit = sum(Decimal(str(l["credit"])) for l in lines)

        journal = JournalEntry(
            company_id=company_id,
            date=sales_note.issue_date or date.today(),
            description=f"Asiento por nota de venta {sales_note.sales_note_number}",
            reference_id=sales_note.id,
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

        # Enlazar con nota de venta
        await self.db.execute(
            update(SalesNote).where(SalesNote.id == sales_note.id).values(journal_id=journal.id)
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

    async def create_journal_from_payroll(self, payroll_id: int, company_id: int, user_id: int) -> JournalEntry:
        res = await self.db.execute(select(Payroll).where(Payroll.id == payroll_id, Payroll.company_id == company_id))
        payroll = res.scalar_one_or_none()
        if not payroll:
            raise NotFoundException("Nómina no encontrada")
        if getattr(payroll, 'journal_id', None):
            existing = await self.db.execute(select(JournalEntry).where(JournalEntry.id == payroll.journal_id, JournalEntry.company_id == company_id))
            return existing.scalar_one()

        # Required accounts (configurable en versión avanzada)
        codes_needed = {
            "salary_expense": "5.1.01.01",
            "employees_payable": "2.1.01.01",
            "iess_payable": "2.1.01.02",
        }
        accounts_map = {}
        for key, code in codes_needed.items():
            row = await self.db.execute(select(Account).where(Account.company_id == company_id, Account.code == code))
            acc = row.scalar_one_or_none()
            if not acc:
                raise NotFoundException(f"Cuenta requerida no encontrada: {code}")
            accounts_map[key] = acc.id

        total_gross = Decimal(str(payroll.total_gross or 0))
        # Para simplificar: neto a empleados y diferencia a IESS (deducciones)
        total_net = Decimal(str(payroll.total_net or 0))
        deductions = total_gross - total_net

        lines = [
            {"account_id": accounts_map["salary_expense"], "description": f"Nómina {payroll.period}", "debit": total_gross, "credit": Decimal('0')},
            {"account_id": accounts_map["employees_payable"], "description": "Por pagar a empleados", "debit": Decimal('0'), "credit": total_net},
        ]
        if deductions > 0:
            lines.append({"account_id": accounts_map["iess_payable"], "description": "IESS por pagar", "debit": Decimal('0'), "credit": deductions})

        total_debit = sum(Decimal(str(l["debit"])) for l in lines)
        total_credit = sum(Decimal(str(l["credit"])) for l in lines)

        journal = JournalEntry(
            company_id=company_id,
            date=payroll.created_at.date(),
            description=f"Asiento de nómina {payroll.period}",
            reference_id=payroll.id,
            origin=JournalOrigin.PAYROLL,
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

        await self.db.execute(update(Payroll).where(Payroll.id == payroll.id).values(journal_id=journal.id, status=PayrollStatus.APPROVED))
        await self.db.commit()
        return journal

    async def create_journal_from_depreciation(self, asset_id: int, company_id: int, user_id: int, *, period_date) -> JournalEntry:
        res = await self.db.execute(select(FixedAsset).where(FixedAsset.id == asset_id, FixedAsset.company_id == company_id))
        asset = res.scalar_one_or_none()
        if not asset:
            raise NotFoundException("Activo fijo no encontrado")

        # Required accounts
        codes_needed = {
            "depreciation_expense": "5.2.01.01",
            "accumulated_depreciation": "1.1.99.01",
        }
        accounts_map = {}
        for key, code in codes_needed.items():
            row = await self.db.execute(select(Account).where(Account.company_id == company_id, Account.code == code))
            acc = row.scalar_one_or_none()
            if not acc:
                raise NotFoundException(f"Cuenta requerida no encontrada: {code}")
            accounts_map[key] = acc.id

        # Cálculo depreciación mensual (línea recta)
        monthly = Decimal(str(asset.acquisition_cost)) / Decimal(str(asset.useful_life_years * 12))

        journal = JournalEntry(
            company_id=company_id,
            date=period_date,
            description=f"Depreciación {asset.code} {period_date}",
            reference_id=asset.id,
            origin=JournalOrigin.MANUAL,
            total_debit=monthly,
            total_credit=monthly,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()

        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts_map["depreciation_expense"], description="Gasto depreciación", debit=monthly, credit=Decimal('0')))
        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts_map["accumulated_depreciation"], description="Depreciación acumulada", debit=Decimal('0'), credit=monthly))

        # Actualizar acumulada
        new_accum = (asset.accumulated_depreciation or 0) + monthly
        await self.db.execute(update(FixedAsset).where(FixedAsset.id == asset.id).values(accumulated_depreciation=new_accum))

        await self.db.commit()
        return journal

    async def create_journal_from_purchase(self, purchase_id: int, company_id: int, user_id: int) -> JournalEntry:
        purchase_result = await self.db.execute(
            select(Purchase).where(Purchase.id == purchase_id, Purchase.company_id == company_id)
        )
        purchase = purchase_result.scalar_one_or_none()
        if not purchase:
            raise NotFoundException("Compra no encontrada")

        if getattr(purchase, 'journal_id', None):
            existing = await self.db.execute(
                select(JournalEntry).where(JournalEntry.id == purchase.journal_id, JournalEntry.company_id == company_id)
            )
            return existing.scalar_one()

        # Cuentas requeridas para compra
        codes_needed = {
            "inventory": "1.1.03.01",
            "iva_input": "1.1.04.01",
            "accounts_payable": "2.1.02.01",
        }
        
        accounts_map = {}
        for key, code in codes_needed.items():
            row = await self.db.execute(select(Account).where(Account.company_id == company_id, Account.code == code))
            acc = row.scalar_one_or_none()
            if acc:
                accounts_map[key] = acc.id

        if not accounts_map:
            print("[WARN] No se encontraron cuentas contables para compras. Se omite asiento.")
            return None

        total_iva = (purchase.iva_amount_15 or 0) + (purchase.iva_amount_5 or 0)
        subtotal = (purchase.subtotal_15 or 0) + (purchase.subtotal_5 or 0) + (purchase.subtotal_0 or 0) + (purchase.subtotal_objeto or 0) + (purchase.subtotal_exento or 0)
        total = (purchase.total_amount or 0)

        lines = [
            {"account_id": accounts_map.get("inventory"), "description": f"Compra {purchase.invoice_number}", "debit": subtotal, "credit": Decimal('0')},
            {"account_id": accounts_map.get("accounts_payable"), "description": "Cuentas por pagar proveedores", "debit": Decimal('0'), "credit": total},
        ]
        
        if Decimal(str(total_iva)) > 0:
            lines.insert(1, {"account_id": accounts_map.get("iva_input"), "description": "IVA en compras", "debit": total_iva, "credit": Decimal('0')})

        lines = [l for l in lines if l["account_id"]]
        total_debit = sum(Decimal(str(l["debit"])) for l in lines)
        total_credit = sum(Decimal(str(l["credit"])) for l in lines)

        journal = JournalEntry(
            company_id=company_id,
            date=purchase.issue_date,
            description=f"Asiento por compra {purchase.invoice_number}",
            reference_id=purchase.id,
            origin=JournalOrigin.PURCHASE,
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

        await self.db.execute(
            update(Purchase).where(Purchase.id == purchase.id).values(journal_id=journal.id)
        )

        await self.db.commit()
        return journal


