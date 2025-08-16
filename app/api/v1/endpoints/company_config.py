from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin, get_db
from app.core.database import get_db
from app.schemas.company_config import CompanyConfigCreate, CompanyConfigUpdate, CompanyConfigResponse
from app.schemas.common import DataResponse
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=DataResponse[CompanyConfigResponse])
async def get_company_config(
    current_user: User = Depends(get_current_active_user)
):
    """Obtener configuración de empresa"""
    # TODO: Implementar servicio de configuración
    return DataResponse(
        data=None,
        message="Configuración de empresa obtenida"
    )


@router.post("/", response_model=DataResponse[CompanyConfigResponse])
async def create_company_config(
    config_data: CompanyConfigCreate,
    current_user: User = Depends(require_admin)
):
    """Crear configuración de empresa"""
    # TODO: Implementar servicio de configuración
    return DataResponse(
        data=None,
        message="Configuración de empresa creada"
    )


@router.put("/", response_model=DataResponse[CompanyConfigResponse])
async def update_company_config(
    config_data: CompanyConfigUpdate,
    current_user: User = Depends(require_admin)
):
    """Actualizar configuración de empresa"""
    # TODO: Implementar servicio de configuración
    return DataResponse(
        data=None,
        message="Configuración de empresa actualizada"
    )
