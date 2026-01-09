from typing import List, Optional, Tuple
from datetime import date
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException
from app.models.bank import ClientBankAccount, ClientBankAccountStatus, Bank, BankInterbank
from app.schemas.client_bank_account import ClientBankAccountCreate, ClientBankAccountUpdate
from app.schemas.common import PaginationParams


class ClientBankAccountService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, account_id: str) -> Optional[ClientBankAccount]:
        res = await self.db.execute(
            select(ClientBankAccount)
            .options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            )
            .where(ClientBankAccount.id == account_id)
        )
        return res.scalar_one_or_none()

    async def list_by_client(self, client_id: int, pagination: PaginationParams) -> tuple[List[ClientBankAccount], int]:
        query = (
            select(ClientBankAccount)
            .options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            )
            .where(ClientBankAccount.client_id == client_id)
        )
        count_query = select(ClientBankAccount.id).select_from(query.subquery())
        total = len((await self.db.execute(count_query)).fetchall())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        items = (await self.db.execute(query)).scalars().all()
        return items, total

    async def create(self, data: ClientBankAccountCreate) -> ClientBankAccount:
        # Deactivate all existing accounts for the client
        await self.db.execute(
            update(ClientBankAccount)
            .where(ClientBankAccount.client_id == data.client_id)
            .values(status=ClientBankAccountStatus.inactive)
        )
        account = ClientBankAccount(
            id=data.id or str(uuid.uuid4()),
            client_id=data.client_id,
            bank_id=data.bank_id,
            bank_interbank_id=data.bank_interbank_id,
            account_type=data.account_type,
            account_number=data.account_number,
            is_interbank=data.is_interbank,
            registration_date=data.registration_date,
            observaciones=getattr(data, "observaciones", None),
            status=ClientBankAccountStatus.active,  # enforce active for the new one
        )
        self.db.add(account)
        await self.db.commit()
        await self.db.refresh(account)
        return account

    async def update(self, account_id: str, data: ClientBankAccountUpdate) -> ClientBankAccount:
        account = await self.get_by_id(account_id)
        if not account:
            raise NotFoundException("Client bank account not found")
        # If status is set to active, deactivate others
        update_data = data.dict(exclude_unset=True)
        if update_data.get("status") == ClientBankAccountStatus.active:
            await self.db.execute(
                update(ClientBankAccount)
                .where(ClientBankAccount.client_id == account.client_id, ClientBankAccount.id != account.id)
                .values(status=ClientBankAccountStatus.inactive)
            )
        for field, value in update_data.items():
            setattr(account, field, value)
        await self.db.commit()
        await self.db.refresh(account)
        return account


