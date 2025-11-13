from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_company_context, get_db, require_admin_or_vendedor
from app.schemas.common import DataResponse, ListResponse
from app.schemas.receivables import (
    AccountReceivableCreate,
    AccountReceivableUpdate,
    AccountReceivableResponse,
    AccountReceivablePaymentCreate,
    AccountReceivablePaymentResponse,
    ReceivableScheduleUpdate,
)
from app.models.receivables import AccountsReceivableStatus
from app.models.user import User
from app.services.receivables_service import ReceivablesService

router = APIRouter()


def receivable_to_dict(r):
    return {
        "id": r.id,
        "company_id": r.company_id,
        "client_id": r.client_id,
        "invoice_id": r.invoice_id,
        "sales_note_id": r.sales_note_id,
        "date_issue": r.date_issue,
        "date_due": r.date_due,
        "total_amount": r.total_amount,
        "balance": r.balance,
        "status": r.status,
        "currency": r.currency,
        "journal_id": r.journal_id,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        # Enriquecidos:
        "client": ({
            "id": getattr(r.client, "id", None),
            "full_name": getattr(r.client, "full_name", None),
            "business_name": getattr(r.client, "business_name", None),
            "identification": getattr(r.client, "identification", None),
        } if getattr(r, "client", None) else None),
        # Del invoice: id y invoice_number
        "invoice": ({
            "id": getattr(r.invoice, "id", None),
            "invoice_number": getattr(r.invoice, "invoice_number", None),
        } if getattr(r, "invoice", None) else None),
        # Sales note (si existe, datos mínimos)
        "sales_note": ({
            "id": getattr(r.sales_note, "id", None),
            "total": getattr(r.sales_note, "total", None),
            "status": getattr(r.sales_note, "status", None),
        } if getattr(r, "sales_note", None) else None),
        # Asiento contable (si existe)
        "journal": ({
            "id": getattr(r.journal_entry, "id", None),
            "date": getattr(r.journal_entry, "date", None),
            "total_debit": getattr(r.journal_entry, "total_debit", None),
            "total_credit": getattr(r.journal_entry, "total_credit", None),
        } if getattr(r, "journal_entry", None) else None),
    }


@router.get("/", response_model=ListResponse[AccountReceivableResponse])
async def list_receivables(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    client_id: Optional[int] = Query(None),
    status: Optional[AccountsReceivableStatus] = Query(None),
    invoice_id: Optional[int] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = ReceivablesService(db)
    items, total = await service.list(company_id, client_id=client_id, status=status, page=page, size=size, invoice_id=invoice_id)
    pages = (total + size - 1) // size
    responses = [AccountReceivableResponse.model_validate(receivable_to_dict(i)) for i in items]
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
    return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)))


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
        return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)), message="Cuenta por cobrar creada")
    except HTTPException:
        raise
    except Exception as e:
        # Map NotFound/Conflict to appropriate statuses
        detail = str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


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
        return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)), message="Cuenta por cobrar actualizada")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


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
        return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)), message="Cobro registrado")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.put("/invoices/{invoice_id}/schedule", response_model=ListResponse[AccountReceivableResponse])
async def update_receivable_schedule(
    invoice_id: int,
    body: ReceivableScheduleUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        updated = await service.update_installment_schedule(company_id, invoice_id, [i.model_dump() for i in body.installments])
        responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in updated]
        return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1, message="Plan de cuotas actualizado")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


