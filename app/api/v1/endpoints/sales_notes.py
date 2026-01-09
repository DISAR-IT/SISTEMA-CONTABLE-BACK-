from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.sales_note import (
    SalesNoteCreate, SalesNoteUpdate, SalesNoteResponse, SalesNoteSearch, 
    SalesNoteStatusUpdate, SalesNoteItemUpdateRequest
)
from app.models.sales_note import SalesNoteStatus
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.sales_note_service import SalesNoteService

router = APIRouter()


def sales_note_to_dict(sales_note):
    """Convertir nota de venta a diccionario para la respuesta"""
    # Helpers para tomar contacto primario
    def pick_primary(items, idx):
        if not items:
            return None
        if isinstance(idx, int) and 0 <= idx < len(items):
            return items[idx]
        return items[0]
    
    # Cliente: compatibilidad con nuevos campos múltiples
    client_email = None
    client_phone = None
    if getattr(sales_note, "client", None):
        client_email = pick_primary(getattr(sales_note.client, "emails", None) or [], getattr(sales_note.client, "primary_email_index", None)) \
            or getattr(sales_note.client, "email", None)
        client_phone = pick_primary(getattr(sales_note.client, "phones", None) or [], getattr(sales_note.client, "primary_phone_index", None)) \
            or getattr(sales_note.client, "phone", None)
    
    # Vendedor: nuevos campos múltiples
    seller_email = None
    seller_phone = None
    seller_name = None
    if getattr(sales_note, "seller", None):
        seller_email = pick_primary(getattr(sales_note.seller, "emails", None) or [], getattr(sales_note.seller, "primary_email_index", None))
        seller_phone = pick_primary(getattr(sales_note.seller, "phones", None) or [], getattr(sales_note.seller, "primary_phone_index", None))
        seller_name = getattr(sales_note.seller, "full_name", None) or getattr(sales_note.seller, "business_name", None)
    
    return {
        "id": sales_note.id,
        "company_id": sales_note.company_id,
        "sales_note_number": sales_note.sales_note_number,
        "client_id": sales_note.client_id,
        "seller_id": getattr(sales_note, "seller_id", None),
        "category_id": getattr(sales_note, "category_id", None),
        "credit_type_id": getattr(sales_note, "credit_type_id", None),
        "payment_form_id": getattr(sales_note, "payment_form_id", None),
        # Nombres/descripcion amigables
        "seller_name": seller_name,
        "category": ({
            "id": getattr(sales_note.category, "id", None),
            "name": getattr(sales_note.category, "name", None),
            "estado": getattr(sales_note.category, "estado", None),
        } if getattr(sales_note, "category", None) else None),
        "credit_type": ({
            "id": getattr(sales_note.credit_type, "id", None),
            "name": getattr(sales_note.credit_type, "name", None),
            "cuotas": getattr(sales_note.credit_type, "cuotas", None),
            "aplica_compra": getattr(sales_note.credit_type, "aplica_compra", None),
            "aplica_venta": getattr(sales_note.credit_type, "aplica_venta", None),
            "estado": getattr(sales_note.credit_type, "estado", None),
        } if getattr(sales_note, "credit_type", None) else None),
        "payment_form": ({
            "id": getattr(sales_note.payment_form, "id", None),
            "name": getattr(sales_note.payment_form, "name", None),
            "description": getattr(sales_note.payment_form, "description", None),
            "code": getattr(sales_note.payment_form, "code", None),
        } if getattr(sales_note, "payment_form", None) else None),
        "client_name": (getattr(sales_note.client, "full_name", None) or getattr(sales_note.client, "business_name", None)) if getattr(sales_note, "client", None) else None,
        "establishment_id": sales_note.establishment_id,
        "warehouse_id": getattr(sales_note, "warehouse_id", None),
        "created_by_user_id": sales_note.created_by_user_id,
        "issue_date": sales_note.issue_date,
        "due_date": sales_note.due_date,
        "payment_date": sales_note.payment_date,
        # NOTA: NO hay access_code ni no_authorization para notas de venta
        
        # Subtotales por tipo de impuesto
        "subtotal_15": sales_note.subtotal_15,
        "subtotal_5": sales_note.subtotal_5,
        "subtotal_0": sales_note.subtotal_0,
        "subtotal_objeto": sales_note.subtotal_objeto,
        "subtotal_exento": sales_note.subtotal_exento,
        
        # Montos de impuestos
        "iva_amount_15": sales_note.iva_amount_15,
        "iva_amount_5": sales_note.iva_amount_5,
        "ice_amount": sales_note.ice_amount,
        "irbpnr_amount": sales_note.irbpnr_amount,
        
        # Totales
        "discount_amount": sales_note.discount_amount,
        "total_amount": sales_note.total_amount,
        "status": sales_note.status,
        "notes": sales_note.notes,
        "terms_conditions": sales_note.terms_conditions,
        "created_at": sales_note.created_at,
        "updated_at": sales_note.updated_at,
        "client": {
            "id": sales_note.client.id,
            "full_name": sales_note.client.full_name,
            "business_name": sales_note.client.business_name,
            "identification": sales_note.client.identification,
            "email": client_email,
            "phone": client_phone,
        } if sales_note.client else None,
        "seller": {
            "id": sales_note.seller.id,
            "full_name": sales_note.seller.full_name,
            "business_name": sales_note.seller.business_name,
            "identification": sales_note.seller.identification,
            "email": seller_email,
            "phone": seller_phone,
        } if sales_note.seller else None,
        "created_by_user": {
            "id": sales_note.created_by_user.id,
            "full_name": sales_note.created_by_user.full_name,
            "email": sales_note.created_by_user.email,
            "username": sales_note.created_by_user.username,
        } if sales_note.created_by_user else None,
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
                "product": {
                    "id": item.product.id,
                    "code": item.product.code,
                    "name": item.product.name,
                } if item.product else None,
                "service": {
                    "id": item.service.id,
                    "code": item.service.code,
                    "name": item.service.name,
                } if item.service else None,
            }
            for item in (sales_note.items or [])
        ],
    }


@router.get("/", response_model=ListResponse[SalesNoteResponse])
async def get_sales_notes(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    client_id: Optional[int] = Query(None, description="ID del cliente"),
    status: Optional[str] = Query(None, description="Estado de la nota de venta"),
    issue_date_from: Optional[str] = Query(None, description="Fecha de emisión desde"),
    issue_date_to: Optional[str] = Query(None, description="Fecha de emisión hasta"),
    due_date_from: Optional[str] = Query(None, description="Fecha de vencimiento desde"),
    due_date_to: Optional[str] = Query(None, description="Fecha de vencimiento hasta"),
    is_paid: Optional[bool] = Query(None, description="Si está pagada"),
    is_overdue: Optional[bool] = Query(None, description="Si está vencida"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de notas de venta de la empresa del usuario"""
    from datetime import datetime
    
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = SalesNoteSearch(
        search=search,
        client_id=client_id,
        status=SalesNoteStatus(status.lower()) if status else None,
        issue_date_from=datetime.fromisoformat(issue_date_from).date() if issue_date_from else None,
        issue_date_to=datetime.fromisoformat(issue_date_to).date() if issue_date_to else None,
        due_date_from=datetime.fromisoformat(due_date_from).date() if due_date_from else None,
        due_date_to=datetime.fromisoformat(due_date_to).date() if due_date_to else None,
        is_paid=is_paid,
        is_overdue=is_overdue
    ) if any([search, client_id, status, issue_date_from, issue_date_to, due_date_from, due_date_to, is_paid is not None, is_overdue is not None]) else None
    
    sales_note_service = SalesNoteService(db)
    sales_notes, total = await sales_note_service.get_sales_notes(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[SalesNoteResponse.model_validate(sales_note_to_dict(sn)) for sn in sales_notes],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de notas de venta obtenida"
    )


@router.get("/{sales_note_id}", response_model=DataResponse[SalesNoteResponse])
async def get_sales_note(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener nota de venta por ID de la empresa del usuario"""
    sales_note_service = SalesNoteService(db)
    sales_note = await sales_note_service.get_sales_note_by_id(sales_note_id, company_id)
    
    if not sales_note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nota de venta no encontrada"
        )
    
    return DataResponse(
        data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
        message="Nota de venta obtenida"
    )


@router.post("/", response_model=DataResponse[SalesNoteResponse])
async def create_sales_note(
    sales_note_data: SalesNoteCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    establishment_id: int = Depends(get_establishment_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva nota de venta en la empresa del usuario"""
    try:
        sales_note_service = SalesNoteService(db)
        sales_note = await sales_note_service.create_sales_note(sales_note_data, company_id, current_user.id, establishment_id, emission_point_id)
        
        return DataResponse(
            data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
            message="Nota de venta creada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.put("/{sales_note_id}", response_model=DataResponse[SalesNoteResponse])
async def update_sales_note(
    sales_note_id: int,
    sales_note_data: SalesNoteUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar nota de venta de la empresa del usuario"""
    try:
        sales_note_service = SalesNoteService(db)
        sales_note = await sales_note_service.update_sales_note(sales_note_id, sales_note_data, company_id)
        
        return DataResponse(
            data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
            message="Nota de venta actualizada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{sales_note_id}/status", response_model=DataResponse[SalesNoteResponse])
async def update_sales_note_status(
    sales_note_id: int,
    status_data: SalesNoteStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar estado de la nota de venta"""
    try:
        sales_note_service = SalesNoteService(db)
        sales_note = await sales_note_service.update_sales_note_status(sales_note_id, status_data, company_id)
        
        return DataResponse(
            data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
            message="Estado de nota de venta actualizado exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.delete("/{sales_note_id}")
async def delete_sales_note(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar nota de venta permanentemente de la empresa del usuario"""
    try:
        sales_note_service = SalesNoteService(db)
        await sales_note_service.delete_sales_note(sales_note_id, company_id)
        
        return DataResponse(
            data=None,
            message="Nota de venta eliminada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{sales_note_id}/cancel", response_model=DataResponse[SalesNoteResponse])
async def cancel_sales_note(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Cancelar nota de venta de la empresa del usuario"""
    try:
        sales_note_service = SalesNoteService(db)
        sales_note = await sales_note_service.cancel_sales_note(sales_note_id, company_id)
        
        return DataResponse(
            data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
            message="Nota de venta cancelada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{sales_note_id}/items/{item_id}", response_model=DataResponse[SalesNoteResponse])
async def update_sales_note_item(
    sales_note_id: int,
    item_id: int,
    item_data: SalesNoteItemUpdateRequest,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar un item específico de la nota de venta"""
    try:
        sales_note_service = SalesNoteService(db)
        # Obtener la nota de venta
        sales_note = await sales_note_service.get_sales_note_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        
        # Verificar que el item pertenece a la nota de venta
        from app.models.sales_note import SalesNoteItem
        from sqlalchemy import select
        result = await db.execute(
            select(SalesNoteItem).where(
                SalesNoteItem.id == item_id,
                SalesNoteItem.sales_note_id == sales_note_id
            )
        )
        item = result.scalar_one_or_none()
        if not item:
            raise NotFoundException("Item no encontrado en esta nota de venta")
        
        # Actualizar el item
        update_data = item_data.item_data.model_dump(exclude_unset=True)
        if update_data:
            from sqlalchemy import update
            await db.execute(
                update(SalesNoteItem)
                .where(SalesNoteItem.id == item_id)
                .values(**update_data)
            )
            await db.commit()
        
        # Recalcular totales de la nota de venta (opcional, puede hacerse en frontend)
        # Por ahora, solo retornamos la nota de venta actualizada
        sales_note = await sales_note_service.get_sales_note_by_id(sales_note_id, company_id)
        
        return DataResponse(
            data=SalesNoteResponse.model_validate(sales_note_to_dict(sales_note)),
            message="Item de nota de venta actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
