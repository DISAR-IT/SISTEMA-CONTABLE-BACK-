from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_company_context, get_optional_establishment_context, get_establishment_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.debit_note_service import DebitNoteService
from app.schemas.debit_note import DebitNoteCreate, DebitNoteResponse, DebitNoteUpdate, DebitNoteStatusUpdate


router = APIRouter()


def debit_note_to_dict(dn):
    return {
        "id": dn.id,
        "company_id": dn.company_id,
        "invoice_id": dn.invoice_id,
        "invoice_number": dn.invoice_number,
        "type_emission_invoice": getattr(dn, "type_emission_invoice", None),
        "payment_method": getattr(dn, "payment_method", None),
        "client_id": dn.client_id,
        "client_name": (getattr(dn.client, "full_name", None) or getattr(dn.client, "business_name", None)) if getattr(dn, "client", None) else None,
        "establishment_id": dn.establishment_id,
        "created_by_user_id": dn.created_by_user_id,
        "issue_date": dn.issue_date,
        "due_date": dn.due_date,
        "payment_date": dn.payment_date,
        "no_authorization": getattr(dn, "no_authorization", None),
        "reason": getattr(dn, "reason", None),
        "subtotal_15": dn.subtotal_15,
        "subtotal_5": dn.subtotal_5,
        "subtotal_0": dn.subtotal_0,
        "subtotal_objeto": dn.subtotal_objeto,
        "subtotal_exento": dn.subtotal_exento,
        "iva_amount_15": dn.iva_amount_15,
        "iva_amount_5": dn.iva_amount_5,
        "ice_amount": dn.ice_amount,
        "irbpnr_amount": dn.irbpnr_amount,
        "discount_amount": dn.discount_amount,
        "total_amount": dn.total_amount,
        "status": dn.status,
        "notes": dn.notes,
        "terms_conditions": dn.terms_conditions,
        "created_at": dn.created_at,
        "updated_at": dn.updated_at,
        "client": {
            "id": dn.client.id,
            "full_name": dn.client.full_name,
            "business_name": dn.client.business_name,
            "identification": dn.client.identification,
            "email": dn.client.email,
            "phone": dn.client.phone,
        } if dn.client else None,
        "created_by_user": {
            "id": dn.created_by_user.id,
            "full_name": dn.created_by_user.full_name,
            "email": dn.created_by_user.email,
        } if dn.created_by_user else None,
        "invoice": {
            "id": dn.invoice.id,
            "invoice_number": dn.invoice.invoice_number,
            "total_amount": dn.invoice.total_amount,
        } if dn.invoice else None,
        "reasons": [
            {
                "id": item.id,
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "discount_percentage": item.discount_percentage,
                "subtotal": item.subtotal,
                "iva_amount": item.iva_amount,
                "ice_amount": item.ice_amount,
                "ice_item_id": getattr(item, "ice_item_id", None),
                "irbpnr_amount": item.irbpnr_amount,
                "total_amount": item.total_amount,
                "created_at": item.created_at,
            }
            for item in dn.reasons
        ] if dn.reasons else []
    }


@router.get("/", response_model=ListResponse[DebitNoteResponse])
async def get_debit_notes(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    service = DebitNoteService(db)
    items, total = await service.get_list(company_id, pagination, point_emission_id)
    pages = (total + size - 1) // size
    responses = [DebitNoteResponse.model_validate(debit_note_to_dict(dn)) for dn in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de notas de débito obtenida")


@router.get("/{debit_note_id}", response_model=DataResponse[DebitNoteResponse])
async def get_debit_note(
    debit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = DebitNoteService(db)
    dn = await service.get_by_id(debit_note_id, company_id)
    if not dn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota de débito no encontrada")
    return DataResponse(data=DebitNoteResponse.model_validate(debit_note_to_dict(dn)), message="Nota de débito obtenida")


@router.post("/", response_model=DataResponse[DebitNoteResponse])
async def create_debit_note(
    debit_note_data: DebitNoteCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = DebitNoteService(db)
        dn = await service.create(debit_note_data, company_id, current_user.id, point_emission_id)
        return DataResponse(data=DebitNoteResponse.model_validate(debit_note_to_dict(dn)), message="Nota de débito creada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{debit_note_id}", response_model=DataResponse[DebitNoteResponse])
async def update_debit_note(
    debit_note_id: int,
    body: DebitNoteUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = DebitNoteService(db)
        dn = await service.update(debit_note_id, company_id, body)
        return DataResponse(data=DebitNoteResponse.model_validate(debit_note_to_dict(dn)), message="Nota de débito actualizada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{debit_note_id}/status", response_model=DataResponse[DebitNoteResponse])
async def update_debit_note_status(
    debit_note_id: int,
    body: DebitNoteStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = DebitNoteService(db)
        dn = await service.update_status(debit_note_id, company_id, body)
        return DataResponse(data=DebitNoteResponse.model_validate(debit_note_to_dict(dn)), message="Estado de nota de débito actualizado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{debit_note_id}/cancel", response_model=DataResponse[DebitNoteResponse])
async def cancel_debit_note(
    debit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = DebitNoteService(db)
        dn = await service.cancel(debit_note_id, company_id)
        return DataResponse(data=DebitNoteResponse.model_validate(debit_note_to_dict(dn)), message="Nota de débito cancelada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{debit_note_id}")
async def delete_debit_note(
    debit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = DebitNoteService(db)
        await service.delete(debit_note_id, company_id)
        return DataResponse(data=None, message="Nota de débito eliminada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))



