from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_admin_or_contador, get_company_context
from app.models.user import User
from app.schemas.company_config import CompanyConfigCreate, CompanyConfigUpdate, CompanyConfigResponse
from app.services.company_config_service import CompanyConfigService

router = APIRouter()


@router.get("/", response_model=CompanyConfigResponse)
async def get_company_config(
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = CompanyConfigService(db)
    config = await service.get_by_company(company_id)
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CompanyConfig no encontrada")
    return CompanyConfigResponse.model_validate(config)


@router.post("/", response_model=CompanyConfigResponse)
async def create_or_update_company_config(
    config_data: CompanyConfigCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = CompanyConfigService(db)
    config_dict = config_data.model_dump(exclude_unset=True)
    config = await service.upsert(company_id, config_dict)
    return CompanyConfigResponse.model_validate(config)


@router.put("/", response_model=CompanyConfigResponse)
async def update_company_config(
    config_data: CompanyConfigUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = CompanyConfigService(db)
    existing = await service.get_by_company(company_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CompanyConfig no encontrada")
    config_dict = config_data.model_dump(exclude_unset=True)
    updated = await service.upsert(company_id, config_dict)
    return CompanyConfigResponse.model_validate(updated)
