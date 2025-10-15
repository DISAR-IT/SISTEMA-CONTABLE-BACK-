from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import date

from app.api.deps import require_admin_or_contador
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.treasury import BankAccountCreate, BankAccountResponse, CashMovementCreate, CashMovementResponse
from app.services.treasury_service import TreasuryService
from app.models.user import User
from app.models.treasury import CashMovementType
from sqlalchemy import select, func


router = APIRouter()


@router.post("/bank_accounts", response_model=DataResponse[BankAccountResponse])
async def create_bank_account(body: BankAccountCreate, current_user: User = Depends(require_admin_or_contador), db: AsyncSession = Depends(get_db)):
    service = TreasuryService(db)
    acct = await service.create_bank_account(current_user.company_id, body)
    return DataResponse(data=acct, message="Cuenta bancaria creada")


@router.get("/bank_accounts", response_model=ListResponse[BankAccountResponse])
async def list_bank_accounts(current_user: User = Depends(require_admin_or_contador), db: AsyncSession = Depends(get_db)):
    service = TreasuryService(db)
    items = await service.list_bank_accounts(current_user.company_id)
    return ListResponse(data=items, total=len(items), page=1, size=len(items) or 1, pages=1, message="Cuentas bancarias")


@router.post("/cash_movements", response_model=DataResponse[CashMovementResponse])
async def create_cash_movement(body: CashMovementCreate, current_user: User = Depends(require_admin_or_contador), db: AsyncSession = Depends(get_db)):
    service = TreasuryService(db)
    movement = await service.register_cash_movement(
        current_user.company_id,
        bank_account_id=body.bank_account_id,
        movement_type=CashMovementType(body.type),
        amount=body.amount,
        date=body.date,
        reference=body.reference,
        description=body.description,
    )
    return DataResponse(data=movement, message="Movimiento registrado")


@router.get("/reports/cashflow", response_model=DataResponse[dict])
async def cashflow_report(month: str, current_user: User = Depends(require_admin_or_contador), db: AsyncSession = Depends(get_db)):
    # month: YYYY-MM
    start = month + "-01"
    # Sumar ingresos y egresos del mes
    inc_q = await db.execute(
        select(func.coalesce(func.sum(CashMovement.amount), 0)).where(
            CashMovement.company_id == current_user.company_id,
            CashMovement.type == CashMovementType.INCOME,
            func.to_char(CashMovement.date, 'YYYY-MM') == month,
        )
    )
    exp_q = await db.execute(
        select(func.coalesce(func.sum(CashMovement.amount), 0)).where(
            CashMovement.company_id == current_user.company_id,
            CashMovement.type == CashMovementType.EXPENSE,
            func.to_char(CashMovement.date, 'YYYY-MM') == month,
        )
    )
    income = inc_q.scalar_one()
    expense = exp_q.scalar_one()
    return DataResponse(data={"month": month, "income": income, "expense": expense, "net": income - expense}, message="Flujo de caja mensual")


