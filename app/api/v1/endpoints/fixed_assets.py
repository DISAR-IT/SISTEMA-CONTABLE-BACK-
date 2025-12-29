from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_contador, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.fixed_assets import FixedAssetCreate, FixedAssetResponse
from app.services.fixed_assets_service import FixedAssetsService
from app.services.accounting_integration import AccountingIntegrationService
from app.models.user import User


router = APIRouter()


@router.post("/assets", response_model=DataResponse[FixedAssetResponse])
async def create_asset(
    body: FixedAssetCreate, 
    current_user: User = Depends(require_admin_or_contador), 
    company_id: int = Depends(get_company_context), 
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = FixedAssetsService(db)
    asset = await service.create_asset(company_id, body, point_emission_id=emission_point_id)
    return DataResponse(data=asset, message="Activo fijo creado")


@router.get("/assets", response_model=ListResponse[FixedAssetResponse])
async def list_assets(
    current_user: User = Depends(require_admin_or_contador), 
    company_id: int = Depends(get_company_context), 
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = FixedAssetsService(db)
    items = await service.list_assets(company_id, point_emission_id=emission_point_id)
    return ListResponse(data=items, total=len(items), page=1, size=len(items) or 1, pages=1, message="Activos fijos")


@router.post("/assets/{asset_id}/depreciate", response_model=DataResponse[dict])
async def depreciate_asset(asset_id: int, period: str, current_user: User = Depends(require_admin_or_contador), company_id: int = Depends(get_company_context), db: AsyncSession = Depends(get_db)):
    # period en formato YYYY-MM-01 (tomamos el día 01)
    from datetime import datetime
    period_date = datetime.strptime(period, "%Y-%m-%d").date()
    integ = AccountingIntegrationService(db)
    j = await integ.create_journal_from_depreciation(asset_id, company_id, current_user.id, period_date=period_date)
    return DataResponse(data={"journal_id": j.id}, message="Depreciación contabilizada")


