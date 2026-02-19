from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import date

from app.api.deps import (
    require_admin_or_contador,
    get_company_context,
    get_optional_establishment_context,
)
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.treasury import (
    BankAccountCreate,
    BankAccountResponse,
    CashMovementCreate,
    CashMovementResponse,
)
from app.services.treasury_service import TreasuryService
from app.models.user import User
from app.models.treasury import CashMovement, CashMovementType, BankAccount
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from app.schemas.treasury import (
    BankAccountCreate,
    BankAccountUpdate,
    BankAccountResponse,
    CashMovementCreate,
    CashMovementResponse,
)


router = APIRouter()


@router.post("/bank_accounts", response_model=DataResponse[BankAccountResponse])
async def create_bank_account(
    body: BankAccountCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = TreasuryService(db)
    acct = await service.create_bank_account(company_id, body, emission_point_id)
    return DataResponse(data=acct, message="Cuenta bancaria creada")


@router.get("/bank_accounts", response_model=ListResponse[BankAccountResponse])
async def get_bank_accounts(
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = TreasuryService(db)
    items = await service.get_bank_accounts(company_id, emission_point_id)
    return ListResponse(
        data=items,
        total=len(items),
        page=1,
        size=len(items) or 1,
        pages=1,
        message="Cuentas bancarias",
    )


@router.put(
    "/bank_accounts/{account_id}", response_model=DataResponse[BankAccountResponse]
)
async def update_bank_account(
    account_id: int,
    body: BankAccountUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = TreasuryService(db)
    try:
        acct = await service.update_bank_account(company_id, account_id, body)
        return DataResponse(data=acct, message="Cuenta bancaria actualizada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/cash_movements", response_model=DataResponse[CashMovementResponse])
async def create_cash_movement(
    body: CashMovementCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = TreasuryService(db)
    movement = await service.create_cash_movement(
        company_id,
        bank_account_id=body.bank_account_id,
        movement_type=CashMovementType(body.type),
        amount=body.amount,
        date=body.date,
        reference=body.reference,
        description=body.description,
        point_emission_id=emission_point_id,
    )
    return DataResponse(data=movement, message="Movimiento registrado")


@router.get("/cash_movements", response_model=ListResponse[CashMovementResponse])
async def get_cash_movements(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    movement_type: Optional[CashMovementType] = Query(None, alias="type"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = TreasuryService(db)
    items, total = await service.get_cash_movements(
        company_id, page, size, movement_type, emission_point_id
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Movimientos de caja",
    )


@router.get("/reports/cashflow", response_model=DataResponse[dict])
async def cashflow_report(
    month: str,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """Reporte mensual de flujo de caja: resumen, agregaciones diarias y movimientos con cuenta bancaria opcional.
    - month: YYYY-MM
    """
    # Calcular rango de fechas del mes
    year = int(month.split("-")[0])
    mon = int(month.split("-")[1])
    from calendar import monthrange

    start_date = date(year, mon, 1)
    end_date = date(year, mon, monthrange(year, mon)[1])

    base_filters = [
        CashMovement.company_id == company_id,
        CashMovement.date >= start_date,
        CashMovement.date <= end_date,
    ]

    if emission_point_id:
        base_filters.append(CashMovement.point_emission_id == emission_point_id)

    # Resumen
    inc_q = await db.execute(
        select(func.coalesce(func.sum(CashMovement.amount), 0)).where(
            *base_filters,
            CashMovement.type == CashMovementType.INCOME,
        )
    )
    exp_q = await db.execute(
        select(func.coalesce(func.sum(CashMovement.amount), 0)).where(
            *base_filters,
            CashMovement.type == CashMovementType.EXPENSE,
        )
    )
    income = inc_q.scalar_one()
    expense = exp_q.scalar_one()

    # Agregación diaria (ingresos y egresos por fecha)
    inc_daily_rs = await db.execute(
        select(
            CashMovement.date,
            func.coalesce(func.sum(CashMovement.amount), 0).label("amount"),
        )
        .where(*base_filters, CashMovement.type == CashMovementType.INCOME)
        .group_by(CashMovement.date)
        .order_by(CashMovement.date)
    )
    exp_daily_rs = await db.execute(
        select(
            CashMovement.date,
            func.coalesce(func.sum(CashMovement.amount), 0).label("amount"),
        )
        .where(*base_filters, CashMovement.type == CashMovementType.EXPENSE)
        .group_by(CashMovement.date)
        .order_by(CashMovement.date)
    )
    inc_daily = {row[0]: row[1] for row in inc_daily_rs}
    exp_daily = {row[0]: row[1] for row in exp_daily_rs}
    # Construir lista diaria unificada
    all_days = sorted(set(list(inc_daily.keys()) + list(exp_daily.keys())))
    daily = []
    for d in all_days:
        di = inc_daily.get(d, 0)
        de = exp_daily.get(d, 0)
        daily.append({"date": d, "income": di, "expense": de, "net": di - de})

    # Movimientos del mes con cuenta bancaria (si existe)
    mov_rs = await db.execute(
        select(CashMovement)
        .options(selectinload(CashMovement.bank_account))
        .where(*base_filters)
        .order_by(CashMovement.date.desc(), CashMovement.id.desc())
    )
    movs = [
        {
            "id": m.id,
            "date": m.date,
            "type": m.type,
            "reference": m.reference,
            "description": m.description,
            "amount": m.amount,
            "bank_account": (
                {
                    "id": m.bank_account.id,
                    "bank_name": m.bank_account.bank_name,
                    "account_number": m.bank_account.account_number,
                    "type": m.bank_account.type,
                }
                if m.bank_account
                else None
            ),
        }
        for m in mov_rs.scalars().all()
    ]

    payload = {
        "month": month,
        "summary": {"income": income, "expense": expense, "net": income - expense},
        "daily": daily,
        "movements": movs,
    }
    return DataResponse(data=payload, message="Flujo de caja mensual")
