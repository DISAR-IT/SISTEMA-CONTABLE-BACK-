from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.treasury import BankAccount, CashMovement, CashMovementType
from app.schemas.treasury import BankAccountCreate, BankAccountUpdate


class TreasuryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Bank Accounts
    async def create_bank_account(
        self,
        company_id: int,
        data: BankAccountCreate,
        point_emission_id: Optional[int] = None,
    ) -> BankAccount:
        acct = BankAccount(
            company_id=company_id,
            point_emission_id=point_emission_id,
            bank_name=data.bank_name,
            account_number=data.account_number,
            type=data.type,
            balance=data.balance,
            account_id=data.account_id,
        )
        self.db.add(acct)
        await self.db.commit()
        # Reload with relationship to avoid MissingGreenlet error in Pydantic validator
        res = await self.db.execute(
            select(BankAccount)
            .options(selectinload(BankAccount.account))
            .where(BankAccount.id == acct.id)
        )
        return res.scalar_one()

    async def get_bank_account_by_id(
        self, account_id: int, company_id: int
    ) -> Optional[BankAccount]:
        res = await self.db.execute(
            select(BankAccount)
            .options(selectinload(BankAccount.account))
            .where(BankAccount.id == account_id, BankAccount.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def get_bank_accounts(
        self, company_id: int, point_emission_id: Optional[int] = None
    ) -> List[BankAccount]:
        query = (
            select(BankAccount)
            .options(selectinload(BankAccount.account))
            .where(BankAccount.company_id == company_id)
        )
        if point_emission_id:
            query = query.where(BankAccount.point_emission_id == point_emission_id)
        res = await self.db.execute(query)
        return res.scalars().all()

    async def update_bank_account(
        self,
        company_id: int,
        account_id: int,
        data: BankAccountUpdate,
    ) -> BankAccount:
        acct = await self.get_bank_account_by_id(account_id, company_id)
        if not acct:
            raise NotFoundException("Cuenta bancaria no encontrada")

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(acct, field, value)

        self.db.add(acct)
        await self.db.commit()
        await self.db.refresh(acct)
        # Reload relation
        res = await self.db.execute(
            select(BankAccount)
            .options(selectinload(BankAccount.account))
            .where(BankAccount.id == acct.id)
        )
        return res.scalar_one()

    # Cash Movements
    async def create_cash_movement(
        self,
        company_id: int,
        *,
        bank_account_id: Optional[int],
        movement_type: CashMovementType,
        amount,
        date,
        reference: str = None,
        description: str = None,
        point_emission_id: Optional[int] = None
    ) -> CashMovement:
        account = None
        if bank_account_id:
            account = await self.get_bank_account_by_id(bank_account_id, company_id)
            if not account:
                raise NotFoundException("Cuenta bancaria no encontrada")

        mov = CashMovement(
            company_id=company_id,
            point_emission_id=point_emission_id,
            bank_account_id=bank_account_id,
            type=movement_type,
            reference=reference,
            description=description,
            amount=amount,
            date=date,
        )
        self.db.add(mov)

        # Update bank balance if linked
        if bank_account_id and account:
            sign = 1 if movement_type == CashMovementType.INCOME else -1
            account.balance = (account.balance or 0) + sign * amount

        await self.db.commit()
        await self.db.refresh(mov)
        return mov

    async def get_cash_movements(
        self,
        company_id: int,
        page: int,
        size: int,
        movement_type: Optional[CashMovementType] = None,
        point_emission_id: Optional[int] = None,
    ) -> Tuple[List[CashMovement], int]:
        query = (
            select(CashMovement)
            .where(CashMovement.company_id == company_id)
            .order_by(CashMovement.date.desc(), CashMovement.id.desc())
        )

        if point_emission_id:
            query = query.where(CashMovement.point_emission_id == point_emission_id)

        if movement_type is not None:
            query = query.where(CashMovement.type == movement_type)
        count_q = select(func.count(CashMovement.id)).select_from(query.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = query.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total
