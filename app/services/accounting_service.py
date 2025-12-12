from typing import List, Tuple, Optional
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, and_
from sqlalchemy.orm import selectinload
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.accounting import Account, JournalEntry, JournalLine, Tax, Retention, AccountType, JournalOrigin
from app.schemas.accounting import (
    AccountCreate, AccountUpdate,
    JournalEntryCreate, JournalEntryUpdate,
)


class AccountingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Accounts
    async def get_account_by_id(self, account_id: int, company_id: int) -> Optional[Account]:
        result = await self.db.execute(
            select(Account).where(Account.id == account_id, Account.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list_accounts(self, company_id: int, search: Optional[str] = None) -> List[Account]:
        query = select(Account).where(Account.company_id == company_id).order_by(Account.code)
        if search:
            like = f"%{search}%"
            query = query.where((Account.code.ilike(like)) | (Account.name.ilike(like)))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_account(self, company_id: int, data: AccountCreate) -> Account:
        if data.parent_id:
            parent = await self.get_account_by_id(data.parent_id, company_id)
            if not parent:
                raise NotFoundException("Cuenta padre no encontrada")
        # Enforce unique code within company
        exists = await self.db.execute(
            select(Account).where(Account.company_id == company_id, Account.code == data.code)
        )
        if exists.scalar_one_or_none():
            raise ConflictException("El código de cuenta ya existe en la empresa")

        account = Account(
            company_id=company_id,
            code=data.code,
            name=data.name,
            type=data.type,  # Enum coerced by SQLAlchemy
            code_sri=data.code_sri,
            parent_id=data.parent_id,
            is_active=data.is_active,
        )
        self.db.add(account)
        await self.db.commit()
        await self.db.refresh(account)
        return account

    async def update_account(self, account_id: int, company_id: int, data: AccountUpdate) -> Account:
        account = await self.get_account_by_id(account_id, company_id)
        if not account:
            raise NotFoundException("Cuenta no encontrada")
        values = data.model_dump(exclude_unset=True)
        if "code" in values and values["code"] != account.code:
            exists = await self.db.execute(
                select(Account).where(Account.company_id == company_id, Account.code == values["code"])
            )
            if exists.scalar_one_or_none():
                raise ConflictException("El código de cuenta ya existe en la empresa")
        if values:
            await self.db.execute(
                update(Account).where(Account.id == account_id, Account.company_id == company_id).values(**values)
            )
            await self.db.commit()
            await self.db.refresh(account)
        return account

    async def delete_account(self, account_id: int, company_id: int) -> bool:
        account = await self.get_account_by_id(account_id, company_id)
        if not account:
            raise NotFoundException("Cuenta no encontrada")
        # Prevent deletion if has children or lines (avoid async lazy-load of relationship)
        children_count_res = await self.db.execute(
            select(func.count()).select_from(Account).where(Account.parent_id == account.id)
        )
        if children_count_res.scalar_one() > 0:
            raise ConflictException("No se puede eliminar una cuenta con cuentas hijas")
        lines_count = await self.db.execute(
            select(func.count()).select_from(JournalLine).where(JournalLine.account_id == account.id)
        )
        if lines_count.scalar_one() > 0:
            raise ConflictException("No se puede eliminar una cuenta utilizada en asientos")
        await self.db.delete(account)
        await self.db.commit()
        return True

    # Journal Entries
    async def get_journal_by_id(self, journal_id: int, company_id: int) -> Optional[JournalEntry]:
        result = await self.db.execute(
            select(JournalEntry)
            .options(selectinload(JournalEntry.lines).selectinload(JournalLine.account))
            .where(JournalEntry.id == journal_id, JournalEntry.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list_journals(
        self, 
        company_id: int, 
        page: int, 
        size: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        account_ids: Optional[List[int]] = None
    ) -> Tuple[List[JournalEntry], int]:
        base_q = (
            select(JournalEntry)
            .options(selectinload(JournalEntry.lines).selectinload(JournalLine.account))
            .where(JournalEntry.company_id == company_id)
        )
        
        # Filtrar por fechas
        if date_from:
            base_q = base_q.where(JournalEntry.date >= date_from)
        if date_to:
            base_q = base_q.where(JournalEntry.date <= date_to)
        
        # Filtrar por cuentas (si se especifican, solo mostrar journals que tengan líneas con esas cuentas)
        if account_ids:
            # Subquery para obtener journal_ids que tienen líneas con las cuentas especificadas
            journal_ids_with_accounts = (
                select(JournalLine.journal_id)
                .where(JournalLine.account_id.in_(account_ids))
                .distinct()
            )
            base_q = base_q.where(JournalEntry.id.in_(journal_ids_with_accounts))
        
        base_q = base_q.order_by(JournalEntry.date.desc(), JournalEntry.id.desc())
        
        count_q = select(func.count()).select_from(base_q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = base_q.offset((page - 1) * size).limit(size)
        result = await self.db.execute(q)
        return result.scalars().all(), total

    async def validate_balanced(self, lines: List[dict]) -> Tuple[Decimal, Decimal]:
        total_debit = sum(Decimal(str(l.get("debit", 0))) for l in lines)
        total_credit = sum(Decimal(str(l.get("credit", 0))) for l in lines)
        if total_debit != total_credit:
            raise ConflictException("El asiento no está balanceado (débitos != créditos)")
        return total_debit, total_credit

    async def create_journal(self, company_id: int, user_id: int, data: JournalEntryCreate) -> JournalEntry:
        # Validate accounts and balance
        account_ids = [l.account_id for l in data.lines]
        if account_ids:
            accs = await self.db.execute(select(Account.id).where(Account.company_id == company_id, Account.id.in_(account_ids)))
            found_ids = {row[0] for row in accs}
            missing = set(account_ids) - found_ids
            if missing:
                raise NotFoundException(f"Cuentas no encontradas: {sorted(missing)}")

        total_debit, total_credit = await self.validate_balanced([l.model_dump() for l in data.lines])

        journal = JournalEntry(
            company_id=company_id,
            date=data.date,
            description=data.description,
            reference_id=data.reference_id,
            origin=data.origin,
            total_debit=total_debit,
            total_credit=total_credit,
            created_by=user_id,
        )
        self.db.add(journal)
        await self.db.flush()

        for l in data.lines:
            jl = JournalLine(
                journal_id=journal.id,
                account_id=l.account_id,
                description=l.description,
                debit=l.debit,
                credit=l.credit,
            )
            self.db.add(jl)

        await self.db.commit()
        created = await self.get_journal_by_id(journal.id, company_id)
        return created

    async def update_journal(self, journal_id: int, company_id: int, data: JournalEntryUpdate) -> JournalEntry:
        journal = await self.get_journal_by_id(journal_id, company_id)
        if not journal:
            raise NotFoundException("Asiento no encontrado")

        values = data.model_dump(exclude_unset=True)
        lines_payload = values.pop("lines", None)

        if values:
            await self.db.execute(
                update(JournalEntry).where(JournalEntry.id == journal_id, JournalEntry.company_id == company_id).values(**values)
            )

        if lines_payload is not None:
            # Replace lines entirely
            await self.db.execute(delete(JournalLine).where(JournalLine.journal_id == journal_id))
            total_debit, total_credit = await self.validate_balanced(lines_payload)
            await self.db.execute(
                update(JournalEntry)
                .where(JournalEntry.id == journal_id)
                .values(total_debit=total_debit, total_credit=total_credit)
            )
            for l in lines_payload:
                self.db.add(JournalLine(
                    journal_id=journal_id,
                    account_id=l["account_id"],
                    description=l.get("description"),
                    debit=l.get("debit", 0),
                    credit=l.get("credit", 0),
                ))

        await self.db.commit()
        updated = await self.get_journal_by_id(journal_id, company_id)
        return updated

    async def delete_journal(self, journal_id: int, company_id: int) -> bool:
        journal = await self.get_journal_by_id(journal_id, company_id)
        if not journal:
            raise NotFoundException("Asiento no encontrado")
        await self.db.execute(delete(JournalLine).where(JournalLine.journal_id == journal_id))
        await self.db.delete(journal)
        await self.db.commit()
        return True


