from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.exceptions import NotFoundException, ConflictException
from app.models.fixed_assets import FixedAsset
from app.models.accounting import Account


class FixedAssetsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_asset(self, company_id: int, data) -> FixedAsset:
        # Validate account belongs to company
        res = await self.db.execute(select(Account).where(Account.id == data.account_id, Account.company_id == company_id))
        acc = res.scalar_one_or_none()
        if not acc:
            raise NotFoundException("Cuenta contable no encontrada")

        asset = FixedAsset(company_id=company_id, **data.model_dump())
        self.db.add(asset)
        await self.db.commit()
        await self.db.refresh(asset)
        return asset

    async def list_assets(self, company_id: int) -> List[FixedAsset]:
        res = await self.db.execute(select(FixedAsset).where(FixedAsset.company_id == company_id))
        return res.scalars().all()


