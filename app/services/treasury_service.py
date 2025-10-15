from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models.treasury import BankAccount, CashMovement, CashMovementType
from app.schemas.treasury import BankAccountCreate


class TreasuryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Bank Accounts
    async def create_bank_account(self, company_id: int, data: BankAccountCreate) -> BankAccount:
        acct = BankAccount(
            company_id=company_id,
            bank_name=data.bank_name,
            account_number=data.account_number,
            type=data.type,
            balance=data.balance,
        )
        self.db.add(acct)
        await self.db.commit()
        await self.db.refresh(acct)
        return acct

    async def get_bank_account(self, account_id: int, company_id: int) -> Optional[BankAccount]:
        res = await self.db.execute(
            select(BankAccount).where(BankAccount.id == account_id, BankAccount.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list_bank_accounts(self, company_id: int) -> List[BankAccount]:
        res = await self.db.execute(select(BankAccount).where(BankAccount.company_id == company_id))
        return res.scalars().all()

    # Cash Movements
    async def register_cash_movement(self, company_id: int, *, bank_account_id: Optional[int], movement_type: CashMovementType, amount, date, reference: str = None, description: str = None) -> CashMovement:
        if bank_account_id:
            account = await self.get_bank_account(bank_account_id, company_id)
            if not account:
                raise NotFoundException("Cuenta bancaria no encontrada")

        mov = CashMovement(
            company_id=company_id,
            bank_account_id=bank_account_id,
            type=movement_type,
            reference=reference,
            description=description,
            amount=amount,
            date=date,
        )
        self.db.add(mov)

        # Update bank balance if linked
        if bank_account_id:
            sign = 1 if movement_type == CashMovementType.INCOME else -1
            account.balance = (account.balance or 0) + sign * amount

        await self.db.commit()
        await self.db.refresh(mov)
        return mov


