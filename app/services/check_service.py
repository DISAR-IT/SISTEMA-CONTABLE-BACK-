from datetime import date
from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    NotFoundException,
    ConflictException,
    BusinessLogicException,
)
from app.models.check import Check, CheckStatus
from app.models.accounting import (
    Account,
    AccountType,
    JournalEntry,
    JournalLine,
    JournalOrigin,
)
from app.models.treasury import BankAccount
from app.models.supplier import Supplier, SupplierGroup
from app.models.payables import AccountPayable
from app.schemas.check import (
    CheckCreate,
    CheckUpdate,
    CheckIssue,
    CheckClear,
    CheckVoid,
    CheckListResponse,
)
from app.schemas.common import PaginationParams


class CheckService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_or_create_bridge_account(self, company_id: int) -> Account:
        """
        Gets or creates the 'Cheques Girados' liability account.
        Standard code: 2110-01
        """
        code = "2110-01"
        stmt = select(Account).where(
            Account.company_id == company_id, Account.code == code
        )
        result = await self.db.execute(stmt)
        account = result.scalar_one_or_none()

        if not account:
            # Check if parent exists? For now assume root or create casually.
            # Ideally this should be more robust in a real chart of accounts.
            account = Account(
                company_id=company_id,
                code=code,
                name="Cheques Girados",
                type=AccountType.LIABILITY,
                is_active=True,
            )
            self.db.add(account)
            await self.db.flush()  # Get ID

        return account

    async def get_check(self, check_id: int, company_id: int) -> Check:
        stmt = (
            select(Check)
            .options(
                selectinload(Check.supplier),
                selectinload(Check.bank_account),
                selectinload(Check.journal_entry),
            )
            .where(Check.id == check_id, Check.company_id == company_id)
        )
        result = await self.db.execute(stmt)
        check = result.scalar_one_or_none()
        if not check:
            raise NotFoundException("Check not found")
        return check

    async def list_checks(
        self,
        company_id: int,
        pagination: PaginationParams,
        status: Optional[CheckStatus] = None,
        supplier_id: Optional[int] = None,
    ) -> Tuple[List[Check], int]:
        query = select(Check).where(Check.company_id == company_id)

        if status:
            query = query.where(Check.status == status)
        if supplier_id:
            query = query.where(Check.supplier_id == supplier_id)

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar() or 0

        # Paginate
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        query = query.options(
            selectinload(Check.supplier), selectinload(Check.bank_account)
        ).order_by(Check.issue_date.desc())

        result = await self.db.execute(query)
        return result.scalars().all(), total

    async def create_check(
        self, data: CheckCreate, user_id: int, company_id: int
    ) -> Check:
        # validate bank account
        bank_stmt = select(BankAccount).where(
            BankAccount.id == data.bank_account_id, BankAccount.company_id == company_id
        )
        if not (await self.db.execute(bank_stmt)).scalar_one_or_none():
            raise NotFoundException("Bank Account not found")

        # Validate supplier if provided
        if data.supplier_id:
            supp_stmt = select(Supplier).where(
                Supplier.id == data.supplier_id, Supplier.company_id == company_id
            )
            if not (await self.db.execute(supp_stmt)).scalar_one_or_none():
                raise NotFoundException("Supplier not found")

        # Check logic: linking to AP usually requires validation
        if data.account_payable_id:
            ap_stmt = select(AccountPayable).where(
                AccountPayable.id == data.account_payable_id,
                AccountPayable.company_id == company_id,
            )
            ap = (await self.db.execute(ap_stmt)).scalar_one_or_none()
            if not ap:
                raise NotFoundException("Account Payable not found")
            if data.amount > ap.balance:
                raise ConflictException("Check amount cannot exceed payable balance")

        check = Check(
            company_id=company_id,
            bank_account_id=data.bank_account_id,
            supplier_id=data.supplier_id,
            purchase_id=data.purchase_id,
            account_payable_id=data.account_payable_id,
            check_number=data.check_number,
            amount=data.amount,
            status=CheckStatus.DRAFT,
            notes=data.notes,
            issue_date=data.issue_date,
            due_date=data.due_date,
            created_by=user_id,
        )
        self.db.add(check)
        await self.db.commit()
        await self.db.refresh(check)
        return check

    async def issue_check(self, check_id: int, user_id: int, company_id: int) -> Check:
        """
        Transitions Check from DRAFT to ISSUED.
        Generates accounting entry:
          Debit: Accounts Payable (Supplier)
          Credit: Checks Issued (Bridge Liability)
        """
        check = await self.get_check(check_id, company_id)

        if check.status != CheckStatus.DRAFT:
            raise ConflictException(f"Cannot issue check in status {check.status}")

        supplier = check.supplier
        if not supplier:
            raise ConflictException(
                "Check must have a supplier to be issued with accounting"
            )

        # Load supplier group for account
        query_group = (
            select(SupplierGroup)
            .options(selectinload(SupplierGroup.account))
            .where(SupplierGroup.id == supplier.group_id)
        )
        group_res = await self.db.execute(query_group)
        group = group_res.scalar_one_or_none()

        if not group or not group.account_id:
            raise ConflictException("Supplier Group does not have a configured account")

        debit_account_id = group.account_id

        # Get Credit Account (Bridge)
        bridge_account = await self._get_or_create_bridge_account(company_id)
        credit_account_id = bridge_account.id

        # Create Journal Entry
        journal = JournalEntry(
            company_id=company_id,
            date=check.issue_date,
            description=f"Emisión de Cheque #{check.check_number} - {supplier.display_name}",
            origin=JournalOrigin.MANUAL,  # Or create a specific origin for Payments?
            total_debit=check.amount,
            total_credit=check.amount,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()

        # Debit Line (Disminuye Pasivo CxP)
        line_debit = JournalLine(
            journal_id=journal.id,
            account_id=debit_account_id,
            description=f"Pago a Proveedor {supplier.display_name}",
            debit=check.amount,
            credit=0,
        )

        # Credit Line (Aumenta Pasivo Cheques Girados)
        line_credit = JournalLine(
            journal_id=journal.id,
            account_id=credit_account_id,
            description=f"Cheque #{check.check_number}",
            debit=0,
            credit=check.amount,
        )

        self.db.add_all([line_debit, line_credit])

        # Update Check
        check.status = CheckStatus.ISSUED
        check.journal_id = journal.id

        # Update AP Balance if linked
        if check.account_payable_id:
            ap = await self.db.get(AccountPayable, check.account_payable_id)
            if ap:
                ap.balance -= check.amount
                # Logic to update AP status (PARTIAL/PAID) could go here

        await self.db.commit()
        await self.db.refresh(check)
        return check

    async def clear_check(
        self, check_id: int, cleared_date: date, user_id: int, company_id: int
    ) -> Check:
        """
        Transitions Check from ISSUED to CLEARED.
        Generates accounting entry:
          Debit: Checks Issued (Bridge Liability)
          Credit: Bank Account (Asset)
        """
        check = await self.get_check(check_id, company_id)

        if check.status != CheckStatus.ISSUED:
            raise ConflictException(f"Cannot clear check in status {check.status}")

        # Get Bank Account Accounting ID
        bank_acc = check.bank_account
        if not bank_acc.account_id:
            raise ConflictException(
                "Bank Account does not have a linked accounting account"
            )

        credit_account_id = bank_acc.account_id

        # Get Debit Account (Bridge)
        bridge_account = await self._get_or_create_bridge_account(company_id)
        debit_account_id = bridge_account.id

        # Create Journal Entry
        journal = JournalEntry(
            company_id=company_id,
            date=cleared_date,
            description=f"Cobro de Cheque #{check.check_number}",
            origin=JournalOrigin.MANUAL,
            total_debit=check.amount,
            total_credit=check.amount,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()

        # Debit Line (Disminuye Pasivo Cheques Girados)
        line_debit = JournalLine(
            journal_id=journal.id,
            account_id=debit_account_id,
            description=f"Efectivización Cheque #{check.check_number}",
            debit=check.amount,
            credit=0,
        )

        # Credit Line (Disminuye Activo Banco)
        line_credit = JournalLine(
            journal_id=journal.id,
            account_id=credit_account_id,
            description=f"Salida de Banco - Cheque #{check.check_number}",
            debit=0,
            credit=check.amount,
        )

        self.db.add_all([line_debit, line_credit])

        # Update Check
        check.status = CheckStatus.CLEARED
        check.cleared_date = cleared_date

        # Optionally update Bank Balance
        # bank_acc.balance -= check.amount

        await self.db.commit()
        await self.db.refresh(check)
        return check

    async def void_check(
        self, check_id: int, reason: Optional[str], user_id: int, company_id: int
    ) -> Check:
        """
        Transitions Check to VOID.
        If ISSUED, needs to reverse the accounting entry.
        If CLEARED, usually requires manual intervention or reverse both entries.
        For now, let's implement ISSUED reversal.
        """
        check = await self.get_check(check_id, company_id)

        if check.status == CheckStatus.VOID:
            raise ConflictException("Check is already voided")

        if check.status == CheckStatus.CLEARED:
            raise ConflictException(
                "Cannot void a cleared check directly. Please revert clearance first."
            )

        if check.status == CheckStatus.ISSUED:
            # Reverse parameters
            original_journal = await self.db.get(JournalEntry, check.journal_id)
            if original_journal:
                reverse_journal = JournalEntry(
                    company_id=company_id,
                    date=date.today(),
                    description=f"ANULACIÓN Cheque #{check.check_number} - {reason or ''}",
                    origin=JournalOrigin.MANUAL,
                    total_debit=check.amount,
                    total_credit=check.amount,
                    created_by=user_id,
                )
                self.db.add(reverse_journal)
                await self.db.flush()

                # Copy lines but swap debit/credit
                # This is a simplification; ideally we iterate original lines
                # But we know the structure from issue_check

                # Get Bridge Account
                bridge_account = await self._get_or_create_bridge_account(company_id)
                bridge_id = bridge_account.id

                # Get Supplier Account (need to re-fetch or store? assume we can get from supplier)
                supplier = check.supplier
                query_group = select(SupplierGroup).where(
                    SupplierGroup.id == supplier.group_id
                )
                group = (await self.db.execute(query_group)).scalar_one()
                supplier_acc_id = group.account_id

                # Revert: Debit Checks Issued (Liability decreases), Credit CxP (Liability increases)
                # Wait, if we VOID, we restore the debt.
                # Entries was: Debit CxP, Credit Checks Issued.
                # Reversal: Debit Checks Issued, Credit CxP.

                line_debit = JournalLine(
                    journal_id=reverse_journal.id,
                    account_id=bridge_id,
                    description=f"Reverso Cheque #{check.check_number}",
                    debit=check.amount,
                    credit=0,
                )

                line_credit = JournalLine(
                    journal_id=reverse_journal.id,
                    account_id=supplier_acc_id,
                    description=f"Restitución deuda - Anulación Cheque",
                    debit=0,
                    credit=check.amount,
                )
                self.db.add_all([line_debit, line_credit])

                # Restore AP balance
                if check.account_payable_id:
                    ap = await self.db.get(AccountPayable, check.account_payable_id)
                    if ap:
                        ap.balance += check.amount

        check.status = CheckStatus.VOID
        check.notes = (check.notes or "") + f" | VOID: {reason}"

        await self.db.commit()
        await self.db.refresh(check)
        return check
