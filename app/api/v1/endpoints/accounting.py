from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.api.deps import require_admin_or_contador, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.schemas.accounting import (
    AccountCreate, AccountUpdate, AccountResponse,
    JournalEntryCreate, JournalEntryUpdate, JournalEntryResponse,
    ValidateEntryRequest, TrialBalanceResponse, TrialBalanceRow,
    BalanceSheetResponse, GeneralBalanceResponse
)
from app.models.user import User
from app.services.accounting_service import AccountingService
from app.models.accounting import Account, JournalEntry, JournalLine


router = APIRouter()


def account_to_dict(a: Account):
    return {
        "id": a.id,
        "code": a.code,
        "name": a.name,
        "type": a.type,
        "code_sri": a.code_sri,
        "parent_id": a.parent_id,
        "is_active": a.is_active,
        "created_at": a.created_at,
        "updated_at": a.updated_at,
        "children": [],
    }


@router.get("/accounts", response_model=ListResponse[AccountResponse])
async def list_accounts(
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = AccountingService(db)
    items = await service.list_accounts(company_id, search, emission_point_id)
    responses = [AccountResponse.model_validate(account_to_dict(a)) for a in items]
    return ListResponse(data=responses, total=len(responses), page=1, size=len(responses) or 1, pages=1, message="Lista de cuentas")


@router.post("/accounts", response_model=DataResponse[AccountResponse])
async def create_account(
    body: AccountCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        created = await service.create_account(company_id, body, emission_point_id)
        return DataResponse(data=AccountResponse.model_validate(account_to_dict(created)), message="Cuenta creada")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/accounts/{account_id}", response_model=DataResponse[AccountResponse])
async def update_account(
    account_id: int,
    body: AccountUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        updated = await service.update_account(account_id, company_id, body)
        return DataResponse(data=AccountResponse.model_validate(account_to_dict(updated)), message="Cuenta actualizada")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/accounts/{account_id}")
async def delete_account(
    account_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        await service.delete_account(account_id, company_id)
        return DataResponse(data=None, message="Cuenta eliminada")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


def journal_to_dict(j: JournalEntry):
    return {
        "id": j.id,
        "date": j.date,
        "description": j.description,
        "reference_id": j.reference_id,
        "origin": j.origin,
        "total_debit": j.total_debit,
        "total_credit": j.total_credit,
        "created_by": j.created_by,
        "created_at": j.created_at,
        "updated_at": j.updated_at,
        "lines": [
            {
                "id": l.id,
                "account_id": l.account_id,
                "description": l.description,
                "debit": l.debit,
                "credit": l.credit,
                "account_code": l.account.code if l.account else None,
                "account_name": l.account.name if l.account else None,
            } for l in (j.lines or [])
        ]
    }


@router.get("/journals", response_model=ListResponse[JournalEntryResponse])
async def list_journals(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    date_from: Optional[date] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    account_ids: Optional[str] = Query(None, description="IDs de cuentas separados por coma (ej: 1,2,3)"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Listar asientos contables con filtros opcionales.
    
    - date_from: Filtrar asientos desde esta fecha
    - date_to: Filtrar asientos hasta esta fecha
    - account_ids: Filtrar asientos que contengan estas cuentas (separadas por coma)
    """
    # Parsear account_ids si se proporcionan
    account_ids_list = None
    if account_ids:
        try:
            account_ids_list = [int(id.strip()) for id in account_ids.split(',') if id.strip()]
            if not account_ids_list:
                account_ids_list = None
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="account_ids debe ser una lista de números enteros separados por coma"
            )
    
    service = AccountingService(db)
    items, total = await service.list_journals(
        company_id, 
        page, 
        size,
        date_from=date_from,
        date_to=date_to,
        account_ids=account_ids_list,
        point_emission_id=emission_point_id
    )
    pages = (total + size - 1) // size
    responses = [JournalEntryResponse.model_validate(journal_to_dict(j)) for j in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de asientos")


@router.post("/journals", response_model=DataResponse[JournalEntryResponse])
async def create_journal(
    body: JournalEntryCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        created = await service.create_journal(company_id, current_user.id, body, emission_point_id)
        return DataResponse(data=JournalEntryResponse.model_validate(journal_to_dict(created)), message="Asiento creado")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/journals/{journal_id}", response_model=DataResponse[JournalEntryResponse])
async def update_journal(
    journal_id: int,
    body: JournalEntryUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        updated = await service.update_journal(journal_id, company_id, body)
        return DataResponse(data=JournalEntryResponse.model_validate(journal_to_dict(updated)), message="Asiento actualizado")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/journals/{journal_id}")
async def delete_journal(
    journal_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = AccountingService(db)
        await service.delete_journal(journal_id, company_id)
        return DataResponse(data=None, message="Asiento eliminado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/validate-entry", response_model=DataResponse[dict])
async def validate_entry(
    body: ValidateEntryRequest,
    current_user: User = Depends(require_admin_or_contador),
    db: AsyncSession = Depends(get_db)
):
    service = AccountingService(db)
    total_debit, total_credit = await service.validate_balanced([l.model_dump() for l in body.lines])
    return DataResponse(data={"total_debit": str(total_debit), "total_credit": str(total_credit)}, message="Asiento balanceado")


@router.get("/reports/trial-balance", response_model=DataResponse[TrialBalanceResponse])
async def trial_balance(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    # SQL-level aggregation example
    # Sumatoria de débitos y créditos por cuenta para la empresa
    q = (
        select(
            Account.id.label("account_id"),
            Account.code.label("account_code"),
            Account.name.label("account_name"),
            func.coalesce(func.sum(JournalLine.debit), 0).label("debit"),
            func.coalesce(func.sum(JournalLine.credit), 0).label("credit"),
        )
        .select_from(JournalLine)
        .join(Account, Account.id == JournalLine.account_id)
        .join(JournalEntry, JournalEntry.id == JournalLine.journal_id)
        .where(JournalEntry.company_id == company_id)
        .group_by(Account.id, Account.code, Account.name)
        .order_by(Account.code)
    )
    if date_from:
        q = q.where(JournalEntry.date >= date_from)
    if date_to:
        q = q.where(JournalEntry.date <= date_to)

    res = await db.execute(q)
    rows = []
    total_debit = 0
    total_credit = 0
    for r in res:
        rows.append(TrialBalanceRow(
            account_id=r.account_id,
            account_code=r.account_code,
            account_name=r.account_name,
            debit=r.debit,
            credit=r.credit,
        ))
        total_debit += r.debit or 0
        total_credit += r.credit or 0

    payload = TrialBalanceResponse(rows=rows, total_debit=total_debit, total_credit=total_credit)
    return DataResponse(data=payload, message="Balance de comprobación")


@router.get("/reports/financial-position", response_model=DataResponse[BalanceSheetResponse])
async def get_financial_position(
    date_to: Optional[date] = Query(None, description="Fecha de corte"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Obtener Estado de Situación Financiera (Balance General Resumido).
    Calcula Activos = Pasivos + Capital.
    Incluye cálculo automático de la utilidad del ejercicio hasta la fecha de corte.
    """
    # Si no se envía fecha, usar hoy
    cutoff_date = date_to or date.today()
    
    service = AccountingService(db)
    report = await service.get_financial_position(company_id, cutoff_date)
    return DataResponse(data=report, message="Estado de Situación Financiera")


@router.get("/reports/general-balance", response_model=DataResponse[GeneralBalanceResponse])
async def get_general_balance(
    date_to: Optional[date] = Query(None, description="Fecha de corte"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Obtener Balance General (Detallado).
    Muestra todas las cuentas de Activo, Pasivo y Patrimonio con sus saldos.
    """
    cutoff_date = date_to or date.today()
    
    service = AccountingService(db)
    report = await service.get_general_balance(company_id, cutoff_date)
    return DataResponse(data=report, message="Balance General")


