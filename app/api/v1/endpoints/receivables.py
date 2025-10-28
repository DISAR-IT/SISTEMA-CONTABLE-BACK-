from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_db, get_company_context
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.receivables import (
    AccountReceivableCreate, AccountReceivableUpdate, AccountReceivableResponse,
    AccountReceivablePaymentCreate, AccountReceivablePaymentResponse
)
from app.models.receivables import AccountsReceivableStatus
from app.models.user import User
from app.services.receivables_service import ReceivablesService


router = APIRouter()


@router.get("/", response_model=ListResponse[AccountReceivableResponse])
async def list_receivables(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    client_id: Optional[int] = Query(None),
    status: Optional[AccountsReceivableStatus] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = ReceivablesService(db)
    items, total = await service.list(company_id, client_id=client_id, status=status, page=page, size=size)
    pages = (total + size - 1) // size
    responses = [AccountReceivableResponse.model_validate(i.__dict__) for i in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages)


@router.get("/{receivable_id}", response_model=DataResponse[AccountReceivableResponse])
async def get_receivable(
    receivable_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = ReceivablesService(db)
    rec = await service.get_by_id(receivable_id, company_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cuenta por cobrar no encontrada")
    return DataResponse(data=AccountReceivableResponse.model_validate(rec.__dict__))


@router.post("/", response_model=DataResponse[AccountReceivableResponse])
async def create_receivable(
    body: AccountReceivableCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        rec = await service.create(company_id, body)
        return DataResponse(data=AccountReceivableResponse.model_validate(rec.__dict__), message="Cuenta por cobrar creada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.put("/{receivable_id}", response_model=DataResponse[AccountReceivableResponse])
async def update_receivable(
    receivable_id: int,
    body: AccountReceivableUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        rec = await service.update(receivable_id, company_id, body)
        return DataResponse(data=AccountReceivableResponse.model_validate(rec.__dict__), message="Cuenta por cobrar actualizada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/payments", response_model=DataResponse[AccountReceivableResponse])
async def register_receivable_payment(
    body: AccountReceivablePaymentCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        rec = await service.register_payment(company_id, current_user.id, body)
        return DataResponse(data=AccountReceivableResponse.model_validate(rec.__dict__), message="Cobro registrado")
    except (NotFoundException, ConflictException) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


