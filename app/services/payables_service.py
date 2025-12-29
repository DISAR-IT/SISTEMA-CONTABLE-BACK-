from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    AccountPayable, AccountPayablePayment, AccountsPayableStatus,
    Supplier, PurchaseSettlement, JournalEntry, JournalLine, JournalOrigin,
    BankAccount, CashMovement, CashMovementType, Account
)
from app.schemas.payables import (
    AccountPayableCreate, AccountPayableUpdate,
    AccountPayablePaymentCreate
)


class PayablesService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_account_payable_by_id(self, payable_id: int, company_id: int) -> Optional[AccountPayable]:
        res = await self.db.execute(
            select(AccountPayable).where(AccountPayable.id == payable_id, AccountPayable.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def get_accounts_payable(self, company_id: int, supplier_id: Optional[int] = None, status: Optional[AccountsPayableStatus] = None, page: int = 1, size: int = 10, point_emission_id: Optional[int] = None) -> Tuple[List[AccountPayable], int]:
        q = select(AccountPayable).where(AccountPayable.company_id == company_id).order_by(AccountPayable.date_issue.desc(), AccountPayable.id.desc())
        if supplier_id:
            q = q.where(AccountPayable.supplier_id == supplier_id)
        if status:
            q = q.where(AccountPayable.status == status)
        if point_emission_id:
            q = q.where(AccountPayable.point_emission_id == point_emission_id)
            
        count_q = select(func.count(AccountPayable.id)).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def create_account_payable(self, company_id: int, data: AccountPayableCreate, point_emission_id: Optional[int] = None) -> AccountPayable:
        supplier = await self.db.scalar(select(Supplier).where(Supplier.id == data.supplier_id, Supplier.company_id == company_id))
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        if data.purchase_settlement_id:
            ps = await self.db.scalar(select(PurchaseSettlement).where(PurchaseSettlement.id == data.purchase_settlement_id, PurchaseSettlement.company_id == company_id))
            if not ps:
                raise NotFoundException("Liquidación de compra no encontrada")
        payable = AccountPayable(
            company_id=company_id,
            point_emission_id=point_emission_id,
            supplier_id=data.supplier_id,
            purchase_settlement_id=data.purchase_settlement_id,
            date_issue=data.date_issue,
            date_due=data.date_due,
            total_amount=data.total_amount,
            balance=data.balance,
            status=data.status or AccountsPayableStatus.PENDING,
            currency=data.currency or "USD",
        )
        self.db.add(payable)
        await self.db.commit()
        await self.db.refresh(payable)
        return payable

    async def update_account_payable(self, payable_id: int, company_id: int, data: AccountPayableUpdate) -> AccountPayable:
        pay = await self.get_account_payable_by_id(payable_id, company_id)
        if not pay:
            raise NotFoundException("Cuenta por pagar no encontrada")
        values = data.model_dump(exclude_unset=True)
        if values:
            await self.db.execute(update(AccountPayable).where(AccountPayable.id == payable_id, AccountPayable.company_id == company_id).values(**values))
            await self.db.commit()
            await self.db.refresh(pay)
        return pay

    async def _get_required_accounts(self, company_id: int) -> dict:
        codes_needed = {
            "providers": "2.1.02.01",  # Proveedores por pagar
            "bank_cash": "1.1.01.01",  # Caja/Bancos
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
        if debit_account_id is None and credit_account_id is None:
            return await self._get_required_accounts(company_id)

        resolved: dict[str, int] = {}

        if debit_account_id is not None:
            acc = await self.db.scalar(select(Account).where(Account.id == debit_account_id, Account.company_id == company_id))
            if not acc:
                raise NotFoundException(f"Cuenta contable (debe) no encontrada: {debit_account_id}")
            resolved["providers"] = debit_account_id

        if credit_account_id is not None:
            acc = await self.db.scalar(select(Account).where(Account.id == credit_account_id, Account.company_id == company_id))
            if not acc:
                raise NotFoundException(f"Cuenta contable (haber) no encontrada: {credit_account_id}")
            resolved["bank_cash"] = credit_account_id

        if "providers" in resolved and "bank_cash" in resolved:
            return resolved

        defaults = await self._get_required_accounts(company_id)
        if "providers" not in resolved:
            resolved["providers"] = defaults["providers"]
        if "bank_cash" not in resolved:
            resolved["bank_cash"] = defaults["bank_cash"]
        return resolved

    async def create_account_payable_payment(self, company_id: int, user_id: int, data: AccountPayablePaymentCreate, point_emission_id: Optional[int] = None) -> AccountPayable:
        pay = await self.get_account_payable_by_id(data.accounts_payable_id, company_id)
        if not pay:
            raise NotFoundException("Cuenta por pagar no encontrada")
        if pay.status == AccountsPayableStatus.PAID:
            raise ConflictException("La cuenta ya está pagada")
        if Decimal(str(data.amount)) <= 0:
            raise ConflictException("El monto debe ser mayor a 0")
        if Decimal(str(data.amount)) > Decimal(str(pay.balance)):
            raise ConflictException("El monto excede el saldo")

        # Movimiento de egreso
        if data.bank_account_id:
            bank = await self.db.scalar(select(BankAccount).where(BankAccount.id == data.bank_account_id, BankAccount.company_id == company_id))
            if not bank:
                raise NotFoundException("Cuenta bancaria no encontrada")
        mov = CashMovement(
            company_id=company_id,
            point_emission_id=point_emission_id,
            bank_account_id=data.bank_account_id,
            type=CashMovementType.EXPENSE,
            reference=f"Pago CxP #{pay.id}",
            description=f"Pago CxP proveedor {pay.supplier_id}",
            amount=data.amount,
            date=data.date,
        )
        self.db.add(mov)
        await self.db.flush()

        accounts = await self._resolve_accounts(company_id, debit_account_id=data.debit_account_id, credit_account_id=data.credit_account_id)
        journal = JournalEntry(
            company_id=company_id,
            point_emission_id=point_emission_id,
            date=data.date,
            description=f"Pago CxP #{pay.id}",
            reference_id=pay.id,
            origin=JournalOrigin.PURCHASE,
            total_debit=data.amount,
            total_credit=data.amount,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()
        # Dr Proveedores, Cr Banco/Caja
        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts["providers"], description="Disminución de proveedores", debit=data.amount, credit=Decimal('0')))
        self.db.add(JournalLine(journal_id=journal.id, account_id=accounts["bank_cash"], description="Egreso por pago", debit=Decimal('0'), credit=data.amount))

        payment = AccountPayablePayment(
            company_id=company_id,
            point_emission_id=point_emission_id,
            accounts_payable_id=pay.id,
            date=data.date,
            amount=data.amount,
            payment_method=data.payment_method,
            bank_account_id=data.bank_account_id,
            cash_movement_id=mov.id,
            journal_id=journal.id,
        )
        self.db.add(payment)

        new_balance = Decimal(str(pay.balance)) - Decimal(str(data.amount))
        pay.balance = new_balance
        pay.status = AccountsPayableStatus.PAID if new_balance == 0 else AccountsPayableStatus.PARTIAL

        await self.db.commit()
        await self.db.refresh(pay)
        return pay


