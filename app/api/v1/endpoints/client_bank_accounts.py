from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date

from app.api.deps import get_db, require_admin_or_vendedor
from app.schemas.client_bank_account import (
    ClientBankAccountCreate,
    ClientBankAccountUpdate,
    ClientBankAccountResponse,
)
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.services.client_bank_account_service import ClientBankAccountService


router = APIRouter()


@router.get("/", response_model=ListResponse[ClientBankAccountResponse])
async def list_client_bank_accounts(
    client_id: int = Query(..., description="Client ID"),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size)
    service = ClientBankAccountService(db)
    items, total = await service.list_by_client(client_id, pagination)
    pages = (total + size - 1) // size
    return ListResponse(
        data=[ClientBankAccountResponse.from_orm_with_relations(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Client bank accounts list fetched",
    )


@router.get("/{account_id}", response_model=DataResponse[ClientBankAccountResponse])
async def get_client_bank_account(
    account_id: str,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    service = ClientBankAccountService(db)
    account = await service.get_by_id(account_id)
    if not account:
        return DataResponse(success=False, message="Client bank account not found", data=None)
    return DataResponse(data=ClientBankAccountResponse.from_orm_with_relations(account), message="Client bank account fetched")


@router.post("/", response_model=DataResponse[ClientBankAccountResponse])
async def create_client_bank_account(
    body: ClientBankAccountCreate,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    service = ClientBankAccountService(db)
    account = await service.create(body)
    # Recargar con relaciones
    account_with_relations = await service.get_by_id(account.id)
    return DataResponse(
        data=ClientBankAccountResponse.from_orm_with_relations(account_with_relations) if account_with_relations else ClientBankAccountResponse.model_validate(account),
        message="Client bank account created"
    )


@router.put("/{account_id}", response_model=DataResponse[ClientBankAccountResponse])
async def update_client_bank_account(
    account_id: str,
    body: ClientBankAccountUpdate,
    _: object = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    service = ClientBankAccountService(db)
    account = await service.update(account_id, body)
    # Recargar con relaciones
    account_with_relations = await service.get_by_id(account.id)
    return DataResponse(
        data=ClientBankAccountResponse.from_orm_with_relations(account_with_relations) if account_with_relations else ClientBankAccountResponse.model_validate(account),
        message="Client bank account updated"
    )


