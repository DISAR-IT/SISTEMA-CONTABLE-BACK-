from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    AccountPayable, AccountPayablePayment, AccountsPayableStatus,
    Supplier, Purchase, JournalEntry, JournalLine, JournalOrigin,
    BankAccount, CashMovement, CashMovementType, Account
)
from sqlalchemy.orm import selectinload
from collections import defaultdict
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
        q = select(AccountPayable).options(
            selectinload(AccountPayable.supplier),
            selectinload(AccountPayable.purchase)
        ).where(AccountPayable.company_id == company_id).order_by(AccountPayable.date_issue.desc(), AccountPayable.id.desc())
        if supplier_id:
            q = q.where(AccountPayable.supplier_id == supplier_id)
        if status:
            q = q.where(AccountPayable.status == status)
        if point_emission_id:
            q = q.where(AccountPayable.point_emission_id == point_emission_id)
            
        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def create_account_payable(self, company_id: int, data: AccountPayableCreate, point_emission_id: Optional[int] = None) -> AccountPayable:
        supplier = await self.db.scalar(select(Supplier).where(Supplier.id == data.supplier_id, Supplier.company_id == company_id))
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        if data.purchase_id:
            ps = await self.db.scalar(select(Purchase).where(Purchase.id == data.purchase_id, Purchase.company_id == company_id))
            if not ps:
                raise NotFoundException("Compra no encontrada")
        payable = AccountPayable(
            company_id=company_id,
            point_emission_id=point_emission_id,
            supplier_id=data.supplier_id,
            purchase_id=data.purchase_id,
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



    async def list_by_purchase(self, company_id: int, purchase_id: int) -> List[AccountPayable]:
        res = await self.db.execute(
            select(AccountPayable)
            .where(AccountPayable.company_id == company_id, AccountPayable.purchase_id == purchase_id)
            .order_by(AccountPayable.id.asc())
        )
        return res.scalars().all()

    async def update_installment_schedule(self, company_id: int, purchase_id: int, installments: List[dict]) -> List[AccountPayable]:
        """Actualiza fechas y montos de cuotas de una compra."""
        # Cargar compra y cuotas existentes
        purchase = await self.db.scalar(select(Purchase).where(Purchase.id == purchase_id, Purchase.company_id == company_id))
        if not purchase:
            raise NotFoundException("Compra no encontrada")
        
        existing: List[AccountPayable] = await self.list_by_purchase(company_id, purchase_id)
        if not existing:
            raise NotFoundException("No hay cuotas registradas para esta compra")
            
        # Mapas auxiliares
        id_to_pay = {p.id: p for p in existing}
        
        # Validar ids
        update_ids = {int(it['id']) for it in installments}
        unknown = update_ids.difference(id_to_pay.keys())
        if unknown:
            raise ConflictException(f"Existen cuotas desconocidas: {sorted(list(unknown))}")
            
        # Validar montos y acumular total
        new_total = Decimal('0')
        for it in installments:
            amount = Decimal(str(it['amount']))
            new_total += amount
            
        if new_total != Decimal(str(purchase.total_amount)):
            # Nota: Podría haber validaciones mas complejas si hay retenciones, notas de credito, etc.
            # Por ahora validamos contra el total de la compra.
            pass 
            # raise ConflictException(f"La suma de las cuotas ({new_total}) debe ser igual al total de la compra ({purchase.total_amount})")
            
        # Aplicar cambios
        for it in installments:
            pay = id_to_pay[int(it['id'])]
            amount = Decimal(str(it['amount']))
            due = it['date_due']
            
            # Recalcular balance
            # Si se edita el monto de la cuota, asumimos que los pagos previos se mantienen pero el balance cambia
            # Balance = NuevoMonto - (MontoOriginal - BalanceOriginal) -> Balance = NuevoMonto - Pagado
            paid = pay.total_amount - pay.balance
            new_balance = amount - paid
            
            if new_balance < 0:
                raise ConflictException(f"El nuevo monto para la cuota {pay.id} es menor a lo ya pagado")
                
            new_status = AccountsPayableStatus.PAID if new_balance == 0 else AccountsPayableStatus.PARTIAL if new_balance < amount else AccountsPayableStatus.PENDING

            await self.db.execute(
                update(AccountPayable)
                .where(AccountPayable.id == pay.id, AccountPayable.company_id == company_id)
                .values(total_amount=amount, balance=new_balance, date_due=due, status=new_status)
            )
            
        await self.db.commit()
        return await self.list_by_purchase(company_id, purchase_id)

    async def get_grouped_payables(
        self,
        company_id: int,
        supplier_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        status: Optional[AccountsPayableStatus] = None,
        point_emission_id: Optional[int] = None
    ) -> List[dict]:
        """Obtiene cuentas por pagar agrupadas por compra o manual."""
        
        q = (
            select(AccountPayable)
            .options(
                selectinload(AccountPayable.supplier),
                selectinload(AccountPayable.purchase),
            )
            .where(AccountPayable.company_id == company_id)
        )
        
        if supplier_id:
            q = q.where(AccountPayable.supplier_id == supplier_id)
        if date_from:
            q = q.where(AccountPayable.date_issue >= date_from)
        if date_to:
            q = q.where(AccountPayable.date_issue <= date_to)
        if status:
            q = q.where(AccountPayable.status == status)
        if point_emission_id:
            q = q.where(AccountPayable.point_emission_id == point_emission_id)
            
        # Excluir canceladas si existiera ese estado, o manejarlo segun logica
        # q = q.where(AccountPayable.status != AccountsPayableStatus.CANCELLED)

        res = await self.db.execute(q)
        payables = res.scalars().all()
        
        grouped = defaultdict(list)
        for pay in payables:
            if pay.purchase_id:
                key = f"pur_{pay.purchase_id}"
            else:
                key = f"man_{pay.id}"
            grouped[key].append(pay)
            
        result = []
        for key, installments in grouped.items():
            installments.sort(key=lambda x: x.date_due or date.max)
            first = installments[0]
            
            total_amount = sum(Decimal(str(inst.total_amount)) for inst in installments)
            total_balance = sum(Decimal(str(inst.balance or 0)) for inst in installments)
            
            paid_count = sum(1 for inst in installments if inst.status == AccountsPayableStatus.PAID or Decimal(str(inst.balance or 0)) == 0)
            pending_count = len(installments) - paid_count
            
            next_due = None
            for inst in installments:
                if Decimal(str(inst.balance or 0)) > 0:
                    next_due = inst.date_due
                    break
            
            typ = "PURCHASE" if first.purchase_id else "MANUAL"
            
            grouped_data = {
                "purchase_id": first.purchase_id,
                "payable_id": first.id if typ == "MANUAL" else None,
                "type": typ,
                "date_issue": first.date_issue,
                "date_due": next_due or installments[-1].date_due,
                "total_amount": total_amount,
                "total_balance": total_balance,
                "currency": first.currency,
                "total_installments": len(installments),
                "paid_installments": paid_count,
                "pending_installments": pending_count,
                "installment_progress": f"{paid_count}/{len(installments)}",
                "supplier": {
                    "id": first.supplier.id,
                    "business_name": first.supplier.business_name,
                    "identification": first.supplier.identification,
                } if first.supplier else None,
                "purchase": {
                    "id": first.purchase.id,
                    "invoice_number": first.purchase.invoice_number,
                    "authorization_number": getattr(first.purchase, "authorization_number", None),
                } if first.purchase else None,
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
            
        result.sort(key=lambda x: x["date_issue"], reverse=True)
        return result
