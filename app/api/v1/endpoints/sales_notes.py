from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_db, get_company_context
from app.schemas.sales_note import (
    SalesNoteCreate, SalesNoteUpdate, SalesNoteResponse, SalesNoteStatusUpdate
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.services.sales_note_service import SalesNoteService
from app.models.sales_note import SalesNoteStatus
from app.models.user import User


router = APIRouter()


def sales_note_to_dict(sn):
    return {
        "id": sn.id,
        "company_id": sn.company_id,
        "client_id": sn.client_id,
        "client_name": (getattr(sn.client, "full_name", None) or getattr(sn.client, "business_name", None)) if getattr(sn, "client", None) else None,
        "establishment_id": sn.establishment_id,
        "emission_date": sn.emission_date,
        "subtotal": sn.subtotal,
        "tax": sn.tax,
        "total": sn.total,
        "status": sn.status,
        "observation": sn.observation,
        "created_at": sn.created_at,
        "updated_at": sn.updated_at,
        "items": [
            {
                "id": it.id,
                "product_id": it.product_id,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "discount": it.discount,
                "tax_value": it.tax_value,
                "total": it.total,
                "created_at": it.created_at,
            }
            for it in (sn.items or [])
        ],
    }


@router.get("/", response_model=ListResponse[SalesNoteResponse])
async def list_sales_notes(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size)
    service = SalesNoteService(db)
    notes, total = await service.list(company_id, pagination)
    pages = (total + size - 1) // size
    data = [SalesNoteResponse.model_validate(sales_note_to_dict(n)) for n in notes]
    return ListResponse(data=data, total=total, page=page, size=size, pages=pages)


@router.get("/{sales_note_id}", response_model=DataResponse[SalesNoteResponse])
async def get_sales_note(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = SalesNoteService(db)
    sn = await service.get_by_id(sales_note_id, company_id)
    if not sn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota de venta no encontrada")
    return DataResponse(data=SalesNoteResponse.model_validate(sales_note_to_dict(sn)))


@router.post("/", response_model=DataResponse[SalesNoteResponse])
async def create_sales_note(
    body: SalesNoteCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = SalesNoteService(db)
        sn = await service.create(body, company_id)
        return DataResponse(data=SalesNoteResponse.model_validate(sales_note_to_dict(sn)), message="Nota de venta creada")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{sales_note_id}", response_model=DataResponse[SalesNoteResponse])
async def update_sales_note(
    sales_note_id: int,
    body: SalesNoteUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    try:
        service = SalesNoteService(db)
        sn = await service.update(sales_note_id, company_id, body)
        return DataResponse(data=SalesNoteResponse.model_validate(sales_note_to_dict(sn)), message="Nota de venta actualizada")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{sales_note_id}/status", response_model=DataResponse[SalesNoteResponse])
async def update_sales_note_status(
    sales_note_id: int,
    body: SalesNoteStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = SalesNoteService(db)
    sn = await service.update_status(sales_note_id, company_id, body.status)
    return DataResponse(data=SalesNoteResponse.model_validate(sales_note_to_dict(sn)), message="Estado actualizado")


@router.delete("/{sales_note_id}")
async def delete_sales_note(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = SalesNoteService(db)
    await service.delete(sales_note_id, company_id)
    return DataResponse(message="Nota de venta eliminada", data=None)


