from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, insert
from app.models.company_config import CompanyConfig


class CompanyConfigService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_company(self, company_id: int) -> Optional[CompanyConfig]:
        result = await self.db.execute(
            select(CompanyConfig).where(CompanyConfig.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def upsert(self, company_id: int, data: dict) -> CompanyConfig:
        config = await self.get_by_company(company_id)
        if config:
            await self.db.execute(
                update(CompanyConfig)
                .where(CompanyConfig.company_id == company_id)
                .values(**data)
            )
            await self.db.commit()
            await self.db.refresh(config)
            return config
        else:
            stmt = insert(CompanyConfig).values(company_id=company_id, **data).returning(CompanyConfig)
            result = await self.db.execute(stmt)
            await self.db.commit()
            return result.scalar_one()
