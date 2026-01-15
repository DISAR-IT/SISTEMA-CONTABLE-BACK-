from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.api.deps import require_admin_or_vendedor, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.credit_note_service import CreditNoteService
from app.schemas.credit_note import CreditNoteCreate, CreditNoteResponse, CreditNoteUpdate, CreditNoteStatusUpdate


router = APIRouter()


def credit_note_to_dict(cn):
    # Obtener información del documento origen
    document_info = None
    if cn.document_type == "invoice" and cn.invoice:
        document_info = {
            "id": cn.invoice.id,
            "type": "invoice",
            "number": cn.invoice.invoice_number
        }
    elif cn.document_type == "sales_note" and cn.sales_note:
        document_info = {
            "id": cn.sales_note.id,
            "type": "sales_note",
            "number": cn.sales_note.sales_note_number
        }
    
    # Calcular liquidado y por liquidar
    # Por ahora, asumimos que si está pagada, el total está liquidado
    liquidado = Decimal("0.00")
    por_liquidar = Decimal(str(cn.total_amount))
    # Manejar status como enum o string
    status_value = cn.status.value if hasattr(cn.status, 'value') else str(cn.status)
    if status_value == "paid":
        liquidado = Decimal(str(cn.total_amount))
        por_liquidar = Decimal("0.00")
    
    # Calcular porcentaje de IVA y valor total de IVA
    iva_total = (cn.iva_amount_15 or Decimal("0")) + (cn.iva_amount_5 or Decimal("0"))
    iva_percentage = None
    if cn.subtotal_15 > 0:
        iva_percentage = Decimal("15.00")
    elif cn.subtotal_5 > 0:
        iva_percentage = Decimal("5.00")
    
    # Obtener el cliente desde el documento origen
    client_obj = None
    if cn.invoice and cn.invoice.client:
        client_obj = cn.invoice.client
    elif cn.sales_note and cn.sales_note.client:
        client_obj = cn.sales_note.client
    
    return {
        "id": cn.id,
        "company_id": cn.company_id,
        "credit_note_number": getattr(cn, "credit_note_number", None),
        "invoice_id": getattr(cn, "invoice_id", None),
        "sales_note_id": getattr(cn, "sales_note_id", None),
        "document_type": getattr(cn, "document_type", None),
        "tipo_nc": getattr(cn, "tipo_nc", None),
        "client_name": (getattr(client_obj, "full_name", None) or getattr(client_obj, "business_name", None)) if client_obj else None,
        "establishment_id": cn.point_emission_id,
        "created_by_user_id": cn.created_by_user_id,
        "issue_date": cn.issue_date,
        "due_date": cn.due_date,
        "payment_date": cn.payment_date,
        "access_code": getattr(cn, "access_code", None),
        "sri_message": getattr(cn, "sri_message", None),
        "xml_content": getattr(cn, "xml_content", None),
        "no_authorization": getattr(cn, "no_authorization", None),
        "reason": getattr(cn, "reason", None),
        "subtotal_15": cn.subtotal_15,
        "subtotal_5": cn.subtotal_5,
        "subtotal_0": cn.subtotal_0,
        "subtotal_objeto": cn.subtotal_objeto,
        "subtotal_exento": cn.subtotal_exento,
        "subtotal_sin_impuestos": getattr(cn, "subtotal_sin_impuestos", Decimal("0")),
        "iva_amount_15": cn.iva_amount_15,
        "iva_amount_5": cn.iva_amount_5,
        "iva_total": iva_total,
        "iva_percentage": iva_percentage,
        "ice_amount": cn.ice_amount,
        "irbpnr_amount": cn.irbpnr_amount,
        "discount_amount": cn.discount_amount,
        "total_amount": cn.total_amount,
        "liquidado": liquidado,
        "por_liquidar": por_liquidar,
        "status": cn.status,
        "notes": cn.notes,
        "terms_conditions": cn.terms_conditions,
        "created_at": cn.created_at,
        "updated_at": cn.updated_at,
        "authorization_date": cn.created_at.date() if status_value == "authorized" else None,
        "client": {
            "id": client_obj.id,
            "full_name": client_obj.full_name,
            "business_name": client_obj.business_name,
            "identification": client_obj.identification,
            "email": client_obj.email,
            "phone": client_obj.phone,
        } if client_obj else None,
        "created_by_user": {
            "id": cn.created_by_user.id,
            "full_name": cn.created_by_user.full_name,
            "email": cn.created_by_user.email,
        } if cn.created_by_user else None,
        "document_info": document_info,
        "invoice": {
            "id": cn.invoice.id,
            "invoice_number": cn.invoice.invoice_number,
            "total_amount": cn.invoice.total_amount,
        } if cn.invoice else None,
        "sales_note": {
            "id": cn.sales_note.id,
            "sales_note_number": cn.sales_note.sales_note_number,
            "total_amount": cn.sales_note.total_amount,
        } if cn.sales_note else None,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "service_id": item.service_id,
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "discount_percentage": item.discount_percentage,
                "subtotal": item.subtotal,
                "iva_amount": item.iva_amount,
                "ice_amount": item.ice_amount,
                "irbpnr_amount": item.irbpnr_amount,
                "total_amount": item.total_amount,
                "created_at": item.created_at,
            }
            for item in cn.items
        ] if cn.items else []
    }


@router.get("/", response_model=ListResponse[CreditNoteResponse])
async def get_credit_notes(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    establishment_id: int = Depends(get_establishment_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    service = CreditNoteService(db)
    items, total = await service.get_list(company_id, pagination, establishment_id, point_emission_id=emission_point_id)
    pages = (total + size - 1) // size
    responses = [CreditNoteResponse.model_validate(credit_note_to_dict(cn)) for cn in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de notas de crédito obtenida")


@router.get("/{credit_note_id}", response_model=DataResponse[CreditNoteResponse])
async def get_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = CreditNoteService(db)
    cn = await service.get_by_id(credit_note_id, company_id)
    if not cn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota de crédito no encontrada")
    return DataResponse(data=CreditNoteResponse.model_validate(credit_note_to_dict(cn)), message="Nota de crédito obtenida")


@router.post("/", response_model=DataResponse[CreditNoteResponse])
async def create_credit_note(
    credit_note_data: CreditNoteCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    establishment_id: int = Depends(get_establishment_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = CreditNoteService(db)
        cn = await service.create(credit_note_data, company_id, current_user.id, establishment_id, point_emission_id=emission_point_id)
        return DataResponse(data=CreditNoteResponse.model_validate(credit_note_to_dict(cn)), message="Nota de crédito creada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{credit_note_id}", response_model=DataResponse[CreditNoteResponse])
async def update_credit_note(
    credit_note_id: int,
    body: CreditNoteUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = CreditNoteService(db)
        cn = await service.update(credit_note_id, company_id, body)
        return DataResponse(data=CreditNoteResponse.model_validate(credit_note_to_dict(cn)), message="Nota de crédito actualizada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{credit_note_id}/status", response_model=DataResponse[CreditNoteResponse])
async def update_credit_note_status(
    credit_note_id: int,
    body: CreditNoteStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = CreditNoteService(db)
        cn = await service.update_status(credit_note_id, company_id, body)
        return DataResponse(data=CreditNoteResponse.model_validate(credit_note_to_dict(cn)), message="Estado de nota de crédito actualizado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{credit_note_id}/cancel", response_model=DataResponse[CreditNoteResponse])
async def cancel_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = CreditNoteService(db)
        cn = await service.cancel(credit_note_id, company_id)
        return DataResponse(data=CreditNoteResponse.model_validate(credit_note_to_dict(cn)), message="Nota de crédito cancelada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{credit_note_id}")
async def delete_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = CreditNoteService(db)
        await service.delete(credit_note_id, company_id)
        return DataResponse(data=None, message="Nota de crédito eliminada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


