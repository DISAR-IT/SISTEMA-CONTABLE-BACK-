from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date
from typing import List

from app.api.deps import get_db, require_admin_or_vendedor, get_company_context
from app.models.user import User
from app.schemas.common import DataResponse
from app.services.authorization_service import AuthorizationService


router = APIRouter()


@router.get("/", response_model=DataResponse[List[str]])
async def get_authorizations(
    bank_id: str = Query(..., description="ID del banco"),
    fecha_desde: date = Query(..., description="Fecha de inicio (YYYY-MM-DD)"),
    fecha_hasta: date = Query(..., description="Fecha de fin (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Obtiene las autorizaciones en formato de archivo para cobros interbancarios.
    Solo genera resultados si el banco es Pacífico.
    """
    service = AuthorizationService(db)
    authorization_lines = await service.get_authorizations(
        bank_id=bank_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        company_id=company_id
    )
    
    return DataResponse(
        data=authorization_lines,
        message="Autorizaciones generadas exitosamente" if authorization_lines else "No se encontraron autorizaciones para el banco especificado"
    )


