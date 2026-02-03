from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.api.deps import require_admin_or_vendedor, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.supplier_credit_note_service import SupplierCreditNoteService
from app.schemas.supplier_credit_note import SupplierCreditNoteCreate, SupplierCreditNoteResponse, SupplierCreditNoteUpdate, SupplierCreditNoteStatusUpdate


router = APIRouter()


def supplier_credit_note_to_dict(cn):
    # Obtener información del documento origen (compra)
    document_info = None
    if cn.purchase:
        document_info = {
            "id": cn.purchase.id,
            "type": "purchase",
            "number": cn.purchase.invoice_number # Número de factura del proveedor
        }
    
    # Calcular liquidado y por liquidar
    liquidado = Decimal("0.00")
    por_liquidar = Decimal(str(cn.total_amount))
    status_value = cn.status.value if hasattr(cn.status, 'value') else str(cn.status)
    # Si consideramos que la NC está "liquidada" cuando se usa o status dice pagado/cancelado?
    # En contexto proveedor, "pagado" no tiene tanto sentido visible, pero si está applied.
    # Usaremos logica similar: paid -> liquidado.
    if status_value == "paid" or status_value == "authorized": # Asumimos autorizado = listo
        # Esto depende de reglas de negocio, pero lo dejo como en credit_note
        pass 
    
    # Calcular porcentaje de IVA
    iva_total = (cn.iva_amount_15 or Decimal("0")) + (cn.iva_amount_5 or Decimal("0"))
    iva_percentage = None
    if cn.subtotal_15 > 0:
        iva_percentage = Decimal("15.00")
    elif cn.subtotal_5 > 0:
        iva_percentage = Decimal("5.00")
    
    supplier_obj = cn.supplier
    if not supplier_obj and cn.purchase:
        supplier_obj = cn.purchase.supplier
    
    return {
        "id": cn.id,
        "company_id": cn.company_id,
        "credit_note_number": getattr(cn, "credit_note_number", None),
        "purchase_id": getattr(cn, "purchase_id", None),
        "document_type": getattr(cn, "document_type", None),
        "tipo_nc": getattr(cn, "tipo_nc", None),
        "supplier_name": supplier_obj.display_name if supplier_obj else None,
        "point_emission_id": cn.point_emission_id,
        "created_by_user_id": cn.created_by_user_id,
        "issue_date": cn.issue_date,
        "due_date": cn.due_date,
        "payment_date": cn.payment_date,
        "access_code": getattr(cn, "access_code", None),
        "sri_message": getattr(cn, "sri_message", None),
        "xml_content": getattr(cn, "xml_content", None),
        "no_authorization": getattr(cn, "no_authorization", None),
        "authorization_number": getattr(cn, "authorization_number", None),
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
        "supplier": {
            "id": supplier_obj.id,
            "full_name": supplier_obj.full_name,
            "business_name": supplier_obj.business_name,
            "identification": supplier_obj.identification,
            "email": supplier_obj.email,
        } if supplier_obj else None,
        "created_by_user": {
            "id": cn.created_by_user.id,
            "full_name": cn.created_by_user.full_name,
            "email": cn.created_by_user.email,
        } if cn.created_by_user else None,
        "document_info": document_info,
        "purchase": {
            "id": cn.purchase.id,
            "invoice_number": cn.purchase.invoice_number,
            "total_amount": cn.purchase.total_amount,
        } if cn.purchase else None,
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


@router.get("/", response_model=ListResponse[SupplierCreditNoteResponse])
async def get_supplier_credit_notes(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    supplier_id: Optional[int] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    service = SupplierCreditNoteService(db)
    items, total = await service.get_list(company_id, pagination, supplier_id=supplier_id)
    pages = (total + size - 1) // size
    responses = [SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)) for cn in items]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de notas de crédito de proveedores obtenida")


@router.get("/{credit_note_id}", response_model=DataResponse[SupplierCreditNoteResponse])
async def get_supplier_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = SupplierCreditNoteService(db)
    cn = await service.get_by_id(credit_note_id, company_id)
    if not cn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nota de crédito no encontrada")
    return DataResponse(data=SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)), message="Nota de crédito obtenida")


@router.post("/", response_model=DataResponse[SupplierCreditNoteResponse])
async def create_supplier_credit_note(
    credit_note_data: SupplierCreditNoteCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    establishment_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = SupplierCreditNoteService(db)
        cn = await service.create(credit_note_data, company_id, current_user.id, establishment_id)
        return DataResponse(data=SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)), message="Nota de crédito creada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{credit_note_id}", response_model=DataResponse[SupplierCreditNoteResponse])
async def update_supplier_credit_note(
    credit_note_id: int,
    body: SupplierCreditNoteUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = SupplierCreditNoteService(db)
        cn = await service.update(credit_note_id, company_id, body)
        return DataResponse(data=SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)), message="Nota de crédito actualizada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{credit_note_id}/status", response_model=DataResponse[SupplierCreditNoteResponse])
async def update_supplier_credit_note_status(
    credit_note_id: int,
    body: SupplierCreditNoteStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = SupplierCreditNoteService(db)
        cn = await service.update_status(credit_note_id, company_id, body)
        return DataResponse(data=SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)), message="Estado de nota de crédito actualizado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{credit_note_id}/cancel", response_model=DataResponse[SupplierCreditNoteResponse])
async def cancel_supplier_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = SupplierCreditNoteService(db)
        cn = await service.cancel(credit_note_id, company_id)
        return DataResponse(data=SupplierCreditNoteResponse.model_validate(supplier_credit_note_to_dict(cn)), message="Nota de crédito cancelada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{credit_note_id}")
async def delete_supplier_credit_note(
    credit_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = SupplierCreditNoteService(db)
        await service.delete(credit_note_id, company_id)
        return DataResponse(data=None, message="Nota de crédito eliminada exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
