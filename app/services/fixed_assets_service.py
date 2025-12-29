from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.exceptions import NotFoundException, ConflictException
from app.models.fixed_assets import FixedAsset
from app.models.accounting import Account


class FixedAssetsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_asset(self, company_id: int, data, point_emission_id: Optional[int] = None) -> FixedAsset:
        # Validate account belongs to company
        res = await self.db.execute(select(Account).where(Account.id == data.account_id, Account.company_id == company_id))
        acc = res.scalar_one_or_none()
        if not acc:
            raise NotFoundException("Cuenta contable no encontrada")

        asset_data = data.model_dump()
        asset_data['point_emission_id'] = point_emission_id
        asset = FixedAsset(company_id=company_id, **asset_data)
        self.db.add(asset)
        await self.db.commit()
        await self.db.refresh(asset)
        return asset

    async def list_assets(self, company_id: int, point_emission_id: Optional[int] = None) -> List[FixedAsset]:
        query = select(FixedAsset).where(FixedAsset.company_id == company_id)
        if point_emission_id:
            query = query.where(FixedAsset.point_emission_id == point_emission_id)
        res = await self.db.execute(query)
        return res.scalars().all()


