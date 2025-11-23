from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date
from typing import List

from app.api.deps import get_db, require_admin_or_vendedor, get_company_context
from app.models.user import User
from app.schemas.common import DataResponse
from app.services.collection_service import CollectionService


router = APIRouter()


@router.get("/", response_model=DataResponse[List[str]])
async def get_collections(
    bank_id: str = Query(..., description="Bank ID"),
    fecha_desde: date = Query(..., description="Start date (YYYY-MM-DD)"),
    fecha_hasta: date = Query(..., description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Get collection lines in file format for interbank collections.
    Supports different banks: Pacifico, Banecuador, Guayaquil, Pichincha.
    Each bank has its own specific format.
    """
    service = CollectionService(db)
    collection_lines = await service.get_collections(
        bank_id=bank_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        company_id=company_id
    )
    
    return DataResponse(
        data=collection_lines,
        message="Collections generated successfully" if collection_lines else "No collections found for the specified bank"
    )

