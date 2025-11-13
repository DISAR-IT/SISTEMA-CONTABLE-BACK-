from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, update, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    AccountReceivable, AccountReceivablePayment, AccountsReceivableStatus,
    Client, Invoice, SalesNote, JournalEntry, JournalLine, JournalOrigin,
    BankAccount, CashMovement, CashMovementType, Account
)
from app.schemas.receivables import (
    AccountReceivableCreate, AccountReceivableUpdate,
    AccountReceivablePaymentCreate
)


class ReceivablesService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, receivable_id: int, company_id: int) -> Optional[AccountReceivable]:
        res = await self.db.execute(
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client),
                selectinload(AccountReceivable.invoice),
                selectinload(AccountReceivable.sales_note),
                selectinload(AccountReceivable.journal_entry),
            )
            .where(AccountReceivable.id == receivable_id, AccountReceivable.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list(self, company_id: int, client_id: Optional[int] = None, status: Optional[AccountsReceivableStatus] = None, page: int = 1, size: int = 10, invoice_id: Optional[int] = None) -> Tuple[List[AccountReceivable], int]:
        q = (
            select(AccountReceivable)
            .options(
                selectinload(AccountReceivable.client),
                selectinload(AccountReceivable.invoice),
                selectinload(AccountReceivable.sales_note),
                selectinload(AccountReceivable.journal_entry),
            )
            .where(AccountReceivable.company_id == company_id)
            .order_by(AccountReceivable.date_issue.desc(), AccountReceivable.id.desc())
        )
        if client_id:
            q = q.where(AccountReceivable.client_id == client_id)
        if status:
            q = q.where(AccountReceivable.status == status)
        if invoice_id:
            q = q.where(AccountReceivable.invoice_id == invoice_id)
        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def list_by_invoice(self, company_id: int, invoice_id: int) -> List[AccountReceivable]:
        res = await self.db.execute(
            select(AccountReceivable).where(AccountReceivable.company_id == company_id, AccountReceivable.invoice_id == invoice_id).order_by(AccountReceivable.id.asc())
        )
        return res.scalars().all()

    async def create(self, company_id: int, data: AccountReceivableCreate) -> AccountReceivable:
        # Validate client and optional links
        client = await self.db.scalar(select(Client).where(Client.id == data.client_id, Client.company_id == company_id))
        if not client:
            raise NotFoundException("Cliente no encontrado")
        if data.invoice_id:
            inv = await self.db.scalar(select(Invoice).where(Invoice.id == data.invoice_id, Invoice.company_id == company_id))
            if not inv:
                raise NotFoundException("Factura no encontrada")
        if data.sales_note_id:
            sn = await self.db.scalar(select(SalesNote).where(SalesNote.id == data.sales_note_id, SalesNote.company_id == company_id))
            if not sn:
                raise NotFoundException("Nota de venta no encontrada")

        receivable = AccountReceivable(
            company_id=company_id,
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
        await self.db.refresh(receivable)
        return receivable

    async def update(self, receivable_id: int, company_id: int, data: AccountReceivableUpdate) -> AccountReceivable:
        rec = await self.get_by_id(receivable_id, company_id)
        if not rec:
            raise NotFoundException("Cuenta por cobrar no encontrada")
        values = data.model_dump(exclude_unset=True)
        if values:
            await self.db.execute(update(AccountReceivable).where(AccountReceivable.id == receivable_id, AccountReceivable.company_id == company_id).values(**values))
            await self.db.commit()
            await self.db.refresh(rec)
        return rec

    async def update_installment_schedule(self, company_id: int, invoice_id: int, installments: List[dict]) -> List[AccountReceivable]:
        """Actualiza fechas y montos de cuotas de una factura.
        - Valida que la suma de montos sea igual al total de la factura.
        - Valida que ninguna cuota quede por debajo de lo ya pagado.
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
        # Suma de pagos aplicados por cuota (sin activar lazy load): agregamos por consulta
        from decimal import Decimal
        paid_rows = await self.db.execute(
            select(AccountReceivablePayment.accounts_receivable_id, func.coalesce(func.sum(AccountReceivablePayment.amount), 0))
            .where(AccountReceivablePayment.accounts_receivable_id.in_(update_ids))
            .group_by(AccountReceivablePayment.accounts_receivable_id)
        )
        paid_map = {rid: Decimal(str(total)) for rid, total in paid_rows.all()}
        # Validar montos y acumular total
        new_total = Decimal('0')
        for it in installments:
            rec = id_to_rec[int(it['id'])]
            amount = Decimal(str(it['amount']))
            already_paid = paid_map.get(rec.id, Decimal('0'))
            if amount < already_paid:
                raise ConflictException(f"La cuota {rec.id} no puede ser menor a lo ya pagado")
            new_total += amount
        if new_total != Decimal(str(inv.total_amount)):
            raise ConflictException("La suma de las cuotas debe ser igual al total de la factura")
        # Aplicar cambios
        for it in installments:
            rec = id_to_rec[int(it['id'])]
            amount = Decimal(str(it['amount']))
            due = it['date_due']
            # Recalcular balance = nuevo total - pagos realizados
            already_paid = paid_map.get(rec.id, Decimal('0'))
            new_balance = amount - already_paid
            await self.db.execute(
                update(AccountReceivable)
                .where(AccountReceivable.id == rec.id, AccountReceivable.company_id == company_id)
                .values(total_amount=amount, balance=new_balance, date_due=due)
            )
        await self.db.commit()
        # Devolver cuotas actualizadas
        return await self.list_by_invoice(company_id, invoice_id)

    async def _get_required_accounts(self, company_id: int) -> dict:
        codes_needed = {
            "bank_cash": "1.1.01.01",  # Caja/Bancos
            "clients": "1.1.02.01",     # Cuentas por cobrar a clientes
        }
        result = {}
        for key, code in codes_needed.items():
            row = await self.db.execute(select(Account).where(Account.company_id == company_id, Account.code == code))
            acc = row.scalar_one_or_none()
            if not acc:
                raise NotFoundException(f"Cuenta requerida no encontrada: {code}")
            result[key] = acc.id
        return result

    async def _resolve_accounts(self, company_id: int, *, debit_account_id: Optional[int], credit_account_id: Optional[int]) -> dict:
        """Permite overrides de cuentas contables. Si se proveen ambas, no consulta defaults."""
        if debit_account_id is None and credit_account_id is None:
            return await self._get_required_accounts(company_id)

        resolved: dict[str, int] = {}

        if debit_account_id is not None:
            acc = await self.db.scalar(select(Account).where(Account.id == debit_account_id, Account.company_id == company_id))
            if not acc:
                raise NotFoundException(f"Cuenta contable (debe) no encontrada: {debit_account_id}")
            resolved["bank_cash"] = debit_account_id

        if credit_account_id is not None:
            acc = await self.db.scalar(select(Account).where(Account.id == credit_account_id, Account.company_id == company_id))
            if not acc:
                raise NotFoundException(f"Cuenta contable (haber) no encontrada: {credit_account_id}")
            resolved["clients"] = credit_account_id

        # Si ambas fueron provistas y válidas, no intentes cargar defaults
        if "bank_cash" in resolved and "clients" in resolved:
            return resolved

        # Completar faltantes con defaults únicamente si hace falta
        defaults = await self._get_required_accounts(company_id)
        if "bank_cash" not in resolved:
            resolved["bank_cash"] = defaults["bank_cash"]
        if "clients" not in resolved:
            resolved["clients"] = defaults["clients"]
        return resolved

    async def register_payment(self, company_id: int, user_id: int, data: AccountReceivablePaymentCreate) -> AccountReceivable:
        rec = await self.get_by_id(data.accounts_receivable_id, company_id)
        if not rec:
            raise NotFoundException("Cuenta por cobrar no encontrada")
        if rec.status == AccountsReceivableStatus.PAID:
            raise ConflictException("La cuenta ya está pagada")
        if Decimal(str(data.amount)) <= 0:
            raise ConflictException("El monto debe ser mayor a 0")
        if Decimal(str(data.amount)) > Decimal(str(rec.balance)):
            raise ConflictException("El monto excede el saldo")

        # Registrar movimiento de caja/banco si corresponde
        cash_movement_id = None
        if data.bank_account_id:
            bank = await self.db.scalar(select(BankAccount).where(BankAccount.id == data.bank_account_id, BankAccount.company_id == company_id))
            if not bank:
                raise NotFoundException("Cuenta bancaria no encontrada")
        
        # Movimiento de ingreso
        mov = CashMovement(
            company_id=company_id,
            bank_account_id=data.bank_account_id,
            type=CashMovementType.INCOME,
            reference=f"Cobro CxC #{rec.id}",
            description=f"Cobro CxC cliente {rec.client_id}",
            amount=data.amount,
            date=data.date,
        )
        self.db.add(mov)
        await self.db.flush()
        cash_movement_id = mov.id

        # Asiento: Dr Banco/Caja, Cr Clientes
        accounts = await self._resolve_accounts(company_id, debit_account_id=data.debit_account_id, credit_account_id=data.credit_account_id)
        journal = JournalEntry(
            company_id=company_id,
            date=data.date,
            description=f"Cobro CxC #{rec.id}",
            reference_id=rec.id,
            origin=JournalOrigin.SALE,
            total_debit=data.amount,
            total_credit=data.amount,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()
        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts["bank_cash"], description="Ingreso por cobro", debit=data.amount, credit=Decimal('0')))
        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts["clients"], description="Disminución de clientes", debit=Decimal('0'), credit=data.amount))

        # Registrar pago
        pay = AccountReceivablePayment(
            company_id=company_id,
            accounts_receivable_id=rec.id,
            date=data.date,
            amount=data.amount,
            payment_method=data.payment_method,
            bank_account_id=data.bank_account_id,
            cash_movement_id=cash_movement_id,
            journal_id=journal.id,
        )
        self.db.add(pay)

        # Actualizar saldo y estado
        new_balance = Decimal(str(rec.balance)) - Decimal(str(data.amount))
        rec.balance = new_balance
        rec.status = AccountsReceivableStatus.PAID if new_balance == 0 else AccountsReceivableStatus.PARTIAL

        await self.db.commit()
        await self.db.refresh(rec)
        return rec


