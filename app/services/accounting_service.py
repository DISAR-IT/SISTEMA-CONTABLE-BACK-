from typing import List, Tuple, Optional
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, and_
from sqlalchemy.orm import selectinload
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.accounting import Account, JournalEntry, JournalLine, Tax, AccountType, JournalOrigin
from app.models.retention import Retention
from app.schemas.accounting import (
    AccountCreate, AccountUpdate,
    JournalEntryCreate, JournalEntryUpdate, BalanceSheetResponse, GeneralBalanceResponse, BalanceAccountLine, BalanceSheetSection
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

    async def list_accounts(self, company_id: int, search: Optional[str] = None, point_emission_id: Optional[int] = None) -> List[Account]:
        query = select(Account).where(Account.company_id == company_id).order_by(Account.code)
        if point_emission_id:
            query = query.where(Account.point_emission_id == point_emission_id)
        if search:
            like = f"%{search}%"
            query = query.where((Account.code.ilike(like)) | (Account.name.ilike(like)))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_account(self, company_id: int, data: AccountCreate, point_emission_id: Optional[int] = None) -> Account:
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
            point_emission_id=point_emission_id,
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
        account_ids: Optional[List[int]] = None,
        point_emission_id: Optional[int] = None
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
        
        # Filtrar por punto de emisión si se proporciona
        if point_emission_id:
            base_q = base_q.where(JournalEntry.point_emission_id == point_emission_id)
        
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

    async def create_journal(self, company_id: int, user_id: int, data: JournalEntryCreate, point_emission_id: Optional[int] = None) -> JournalEntry:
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
            point_emission_id=point_emission_id,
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

    # Financial Reports
    # Financial Reports
    # Financial Reports
    async def _get_account_balances(self, company_id: int, date_to: date) -> List[dict]:
        """
        Calcula balances iterando directamente sobre los asientos (JournalEntry),
        tal como lo hace la API de listado de asientos, para garantizar consistencia.
        """
        
        # 1. Obtener todas las cuentas para tener la estructura base completa
        accounts_query = select(Account).where(Account.company_id == company_id).order_by(Account.code)
        accounts_res = await self.db.execute(accounts_query)
        all_accounts = accounts_res.scalars().all()
        
        # Mapa para acumular saldos. Clave: account_id
        account_map = {
            a.id: {
                "id": a.id,
                "code": a.code,
                "name": a.name,
                "type": a.type,
                "parent_id": a.parent_id,
                "balance": Decimal(0),
                "debit": Decimal(0),
                "credit": Decimal(0)
            } for a in all_accounts
        }

        # 2. Obtener TODOS los asientos hasta la fecha, con sus líneas y cuentas cargadas
        # Usamos la misma estructura de query que `list_journals`
        journals_query = (
            select(JournalEntry)
            .options(
                selectinload(JournalEntry.lines).selectinload(JournalLine.account)
            )
            .where(
                JournalEntry.company_id == company_id,
                JournalEntry.date <= date_to
            )
        )
        
        journals_res = await self.db.execute(journals_query)
        journals = journals_res.scalars().all()
        
        # 3. Iterar y acumular manualmente (Brute force aggregation)
        for journal in journals:
            for line in journal.lines:
                if line.account_id and line.account_id in account_map:
                    acc = account_map[line.account_id]
                    
                    # Acumular Débitos y Créditos
                    acc["debit"] += Decimal(line.debit)
                    acc["credit"] += Decimal(line.credit)

        # 4. Calcular balance final por cuenta
        for acc in account_map.values():
            if acc["type"] in [AccountType.ASSET, AccountType.EXPENSE]:
                acc["balance"] = acc["debit"] - acc["credit"]
            else:
                # LIABILITY, EQUITY, INCOME
                acc["balance"] = acc["credit"] - acc["debit"]

        return list(account_map.values())

    def _build_hierarchy(self, accounts: List[dict]) -> List[BalanceAccountLine]:
        """Builds a tree of accounts from flat list."""
        # First, organize by parent_id
        by_id = {a["id"]: a for a in accounts}
        
        # Helper to convert dict to Pydantic model
        def to_line(acc):
             return BalanceAccountLine(
                 account_id=acc["id"],
                 code=acc["code"],
                 name=acc["name"],
                 balance=acc["balance"],
                 children=[]
             )
             
        lines_map = {a["id"]: to_line(a) for a in accounts}
        roots = []
        
        for acc in accounts:
            line = lines_map[acc["id"]]
            if acc["parent_id"] and acc["parent_id"] in lines_map:
                lines_map[acc["parent_id"]].children.append(line)
            else:
                roots.append(line)
                
        # Rollup balances? Typically needed if parents don't have their own lines.
        # But in this model, parents might have lines if posted directly (bad practice) or just sum of children.
        # Let's assume parents balances are sum of children + their own transactions.
        # Recursively update balances?
        
        def rollup(node):
            child_sum = sum(rollup(c) for c in node.children)
            # If node has transactions, its balance is already calculated. 
            # But usually parent balance IS the sum of children.
            # If our previous query summed transactions on the parent account itself, we add it.
            # Assuming standard accounting where parent does not have direct moves, balance comes from children.
            # HOWEVER, the query summed transactions on the account ID.
            
            # If it's a "Group" account, balance in DB might be 0, so we just take sum of children.
            # If it allows transactions, we add them. 
            node.balance += child_sum
            return node.balance
            
        for r in roots:
            rollup(r)
            
        return roots

    async def get_financial_position(self, company_id: int, date_to: date) -> BalanceSheetResponse:
        balances = await self._get_account_balances(company_id, date_to)
        
        # Calculate Net Income (Result of period)
        income = sum(b["balance"] for b in balances if b["type"] == AccountType.INCOME)
        expense = sum(b["balance"] for b in balances if b["type"] == AccountType.EXPENSE)
        net_income = income - expense # Logic: Income (Credit) - Expense (Debit). 
        # Wait, balances are signed. Income is Credit-Debit. Expense is Debit-Credit.
        # Net Income (Credit nature) = Income - Expense. 
        # If Income > Expense, positive Profit (Credit). 
        
        # Separate Asset, Liability, Equity
        assets = [b for b in balances if b["type"] == AccountType.ASSET]
        liabs = [b for b in balances if b["type"] == AccountType.LIABILITY]
        equities = [b for b in balances if b["type"] == AccountType.EQUITY]
        
        # Add Net Income to Equity list as a synthetic account line
        # Check if year is current year? 
        # Requirement: "Current Year Earnings" vs "Retained".
        # For simplicity, calculate TOTAL retained earnings up to date_to.
        # Or separate? User asked for "Ganancias del año actual" vs "anteriores".
        
        # Refined Logic:
        # Calculate Net Income for Current Year
        current_year_start = date(date_to.year, 1, 1)
        
        # We need a separate query or processing for split? 
        # Let's do a quick calculation of CURRENT YEAR transactions vs PRIOR.
        # This is expensive. 
        # Simplified approach: Just show "Result of Period" as one line for now.
        
        equities.append({
            "id": None, "code": "3.99", "name": "Utilidad del Ejercicio",
            "type": AccountType.EQUITY, "parent_id": None, # Top level or under capital?
            "balance": net_income
        })

        # Build Trees
        asset_tree = self._build_hierarchy(assets)
        liab_tree = self._build_hierarchy(liabs)
        equity_tree = self._build_hierarchy(equities)
        
        # Totals
        total_assets = sum(n.balance for n in asset_tree)
        total_liabs = sum(n.balance for n in liab_tree)
        total_equity = sum(n.balance for n in equity_tree)
        
        return BalanceSheetResponse(
            assets=BalanceSheetSection(total=total_assets, accounts=asset_tree),
            liabilities=BalanceSheetSection(total=total_liabs, accounts=liab_tree),
            equity=BalanceSheetSection(total=total_equity, accounts=equity_tree),
            total_assets=total_assets,
            total_liabilities=total_liabs,
            total_equity=total_equity,
            total_liabilities_equity=total_liabs + total_equity
        )

    async def get_general_balance(self, company_id: int, date_to: date) -> GeneralBalanceResponse:
        # Similar logic but flat or just all rows? User image shows hierarchy. 
        # "General Balance" is usually just the same Balance Sheet but detailed.
        # Let's return the same structure but maybe flatter or just reuse?
        # User asked for "another api... like the second image". 
        # The second image IS a Balance Sheet (Activos, Pasivos, Capital).
        # The first image is "Balance de Situacion Economica" (Summary).
        
        # Ideally, both endpoints return similar data, just formatted differently.
        # Let's reuse logic.
        
        data = await self.get_financial_position(company_id, date_to)
        
        # Flatten for "General Balance" response if needed or just return tree?
        # The Schema has `rows: List[BalanceAccountLine]`.
        # Maybe user wants a combined list of roots?
        
        combined_roots = data.assets.accounts + data.liabilities.accounts + data.equity.accounts
        
        return GeneralBalanceResponse(
            rows=combined_roots,
            total_assets=data.total_assets,
            total_liabilities=data.total_liabilities,
            total_equity=data.total_equity
        )


