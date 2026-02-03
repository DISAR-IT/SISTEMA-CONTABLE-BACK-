from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_db, get_company_context, get_optional_establishment_context
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.payables import (
    AccountPayableCreate, AccountPayableUpdate, AccountPayableResponse,
    AccountPayablePaymentCreate, AccountPayablePaymentResponse, PayableReportItem
)
from datetime import date
from typing import Optional, List
from app.models.payables import AccountsPayableStatus
from app.models.user import User
from app.services.payables_service import PayablesService


router = APIRouter()


@router.get("/", response_model=ListResponse[AccountPayableResponse])
async def get_accounts_payable(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    supplier_id: Optional[int] = Query(None),
    status: Optional[AccountsPayableStatus] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayablesService(db)
    items, total = await service.get_accounts_payable(company_id, supplier_id=supplier_id, status=status, page=page, size=size, point_emission_id=emission_point_id)
    pages = (total + size - 1) // size
    responses = [AccountPayableResponse.model_validate(i.__dict__) for i in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages)



@router.put("/purchases/{purchase_id}/schedule", response_model=ListResponse[AccountPayableResponse])
async def update_purchase_schedule(
    purchase_id: int,
    installments: List[dict],
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayablesService(db)
        items = await service.update_installment_schedule(company_id, purchase_id, installments)
        responses = [AccountPayableResponse.model_validate(i.__dict__) for i in items]
        return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1)
    except (NotFoundException, ConflictException) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/report", response_model=ListResponse[PayableReportItem])
async def get_payables_report(
    supplier_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    status: Optional[AccountsPayableStatus] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayablesService(db)
    items = await service.get_grouped_payables(
        company_id, 
        supplier_id=supplier_id, 
        date_from=date_from, 
        date_to=date_to, 
        status=status, 
        point_emission_id=emission_point_id
    )
    # items ya son dicts con la estructura correcta
    return ListResponse(data=items, total=len(items), page=1, size=len(items), pages=1)


@router.get("/{payable_id}", response_model=DataResponse[AccountPayableResponse])
async def get_account_payable(
    payable_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayablesService(db)
    pay = await service.get_account_payable_by_id(payable_id, company_id)
    if not pay:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cuenta por pagar no encontrada")
    return DataResponse(data=AccountPayableResponse.model_validate(pay.__dict__))


@router.post("/", response_model=DataResponse[AccountPayableResponse])
async def create_account_payable(
    body: AccountPayableCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayablesService(db)
        pay = await service.create_account_payable(company_id, body, emission_point_id)
        return DataResponse(data=AccountPayableResponse.model_validate(pay.__dict__), message="Cuenta por pagar creada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.put("/{payable_id}", response_model=DataResponse[AccountPayableResponse])
async def update_account_payable(
    payable_id: int,
    body: AccountPayableUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayablesService(db)
        pay = await service.update_account_payable(payable_id, company_id, body)
        return DataResponse(data=AccountPayableResponse.model_validate(pay.__dict__), message="Cuenta por pagar actualizada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/payments", response_model=DataResponse[AccountPayableResponse])
async def create_account_payable_payment(
    body: AccountPayablePaymentCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayablesService(db)
        pay = await service.create_account_payable_payment(company_id, current_user.id, body, emission_point_id)
        return DataResponse(data=AccountPayableResponse.model_validate(pay.__dict__), message="Pago registrado")
    except (NotFoundException, ConflictException) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))



