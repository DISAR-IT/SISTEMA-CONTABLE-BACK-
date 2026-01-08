from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.invoice import (
    InvoiceCreate, InvoiceUpdate, InvoiceResponse, InvoiceSearch, 
    InvoiceStatusUpdate, InvoiceItemUpdateRequest, InvoiceAuthorizationUpdate
)
from app.models.invoice import InvoiceStatus
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.invoice_service import InvoiceService
from app.services.xml_invoice_service import (
    generar_clave_acceso_from_invoice_dict,
    generar_xml_factura_desde_dict,
    firmar_xml_bytes,
)
from app.services.certificate_service import get_certificate_bytes_for_signing

router = APIRouter()


def invoice_to_dict(invoice):
    """Convertir factura a diccionario para la respuesta"""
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
    if getattr(invoice, "client", None):
        client_email = pick_primary(getattr(invoice.client, "emails", None) or [], getattr(invoice.client, "primary_email_index", None)) \
            or getattr(invoice.client, "email", None)
        client_phone = pick_primary(getattr(invoice.client, "phones", None) or [], getattr(invoice.client, "primary_phone_index", None)) \
            or getattr(invoice.client, "phone", None)
    
    # Vendedor: nuevos campos múltiples
    seller_email = None
    seller_phone = None
    seller_name = None
    if getattr(invoice, "seller", None):
        seller_email = pick_primary(getattr(invoice.seller, "emails", None) or [], getattr(invoice.seller, "primary_email_index", None))
        seller_phone = pick_primary(getattr(invoice.seller, "phones", None) or [], getattr(invoice.seller, "primary_phone_index", None))
        seller_name = getattr(invoice.seller, "full_name", None) or getattr(invoice.seller, "business_name", None)
    
    return {
        "id": invoice.id,
        "company_id": invoice.company_id,
        "invoice_number": invoice.invoice_number,
        "client_id": invoice.client_id,
        "seller_id": getattr(invoice, "seller_id", None),
        "category_id": getattr(invoice, "category_id", None),
        "credit_type_id": getattr(invoice, "credit_type_id", None),
        "payment_form_id": getattr(invoice, "payment_form_id", None),
        # Nombres/descripcion amigables
        "seller_name": seller_name,
        "category": ({
            "id": getattr(invoice.category, "id", None),
            "name": getattr(invoice.category, "name", None),
            "estado": getattr(invoice.category, "estado", None),
        } if getattr(invoice, "category", None) else None),
        "credit_type": ({
            "id": getattr(invoice.credit_type, "id", None),
            "name": getattr(invoice.credit_type, "name", None),
            "cuotas": getattr(invoice.credit_type, "cuotas", None),
            "aplica_compra": getattr(invoice.credit_type, "aplica_compra", None),
            "aplica_venta": getattr(invoice.credit_type, "aplica_venta", None),
            "estado": getattr(invoice.credit_type, "estado", None),
        } if getattr(invoice, "credit_type", None) else None),
        "payment_form": ({
            "id": getattr(invoice.payment_form, "id", None),
            "name": getattr(invoice.payment_form, "name", None),
            "description": getattr(invoice.payment_form, "description", None),
            "code": getattr(invoice.payment_form, "code", None),
        } if getattr(invoice, "payment_form", None) else None),
        "client_name": (getattr(invoice.client, "full_name", None) or getattr(invoice.client, "business_name", None)) if getattr(invoice, "client", None) else None,
        "establishment_id": invoice.establishment_id,
        "warehouse_id": getattr(invoice, "warehouse_id", None),
        "created_by_user_id": invoice.created_by_user_id,
        "issue_date": invoice.issue_date,
        "due_date": invoice.due_date,
        "payment_date": invoice.payment_date,
        "access_code": getattr(invoice, "access_code", None),
        "reason_error": getattr(invoice, "reason_error", None),
        "no_authorization": getattr(invoice, "no_authorization", None),
        
        # Subtotales por tipo de impuesto
        "subtotal_15": invoice.subtotal_15,
        "subtotal_5": invoice.subtotal_5,
        "subtotal_0": invoice.subtotal_0,
        "subtotal_objeto": invoice.subtotal_objeto,
        "subtotal_exento": invoice.subtotal_exento,
        
        # Montos de impuestos
        "iva_amount_15": invoice.iva_amount_15,
        "iva_amount_5": invoice.iva_amount_5,
        "ice_amount": invoice.ice_amount,
        "irbpnr_amount": invoice.irbpnr_amount,
        
        # Totales
        "discount_amount": invoice.discount_amount,
        "total_amount": invoice.total_amount,
        "status": invoice.status,
        "notes": invoice.notes,
        "terms_conditions": invoice.terms_conditions,
        "created_at": invoice.created_at,
        "updated_at": invoice.updated_at,
        "client": {
            "id": invoice.client.id,
            "full_name": invoice.client.full_name,
            "business_name": invoice.client.business_name,
            "identification": invoice.client.identification,
            "email": client_email,
            "phone": client_phone,
            # Campos requeridos por ClientResponse
            "client_type": invoice.client.client_type,
            "is_taxpayer": invoice.client.is_taxpayer,
            "retention_percentage": invoice.client.retention_percentage,
            "is_active": invoice.client.is_active,
            "created_at": invoice.client.created_at,
            "addresses": getattr(invoice.client, "addresses", []) or [],
            "phones": getattr(invoice.client, "phones", []) or [],
            "emails": getattr(invoice.client, "emails", []) or [],
            "primary_address": invoice.client.primary_address,
        } if invoice.client else None,
        "seller": {
            "id": invoice.seller.id,
            "full_name": invoice.seller.full_name,
            "identification": invoice.seller.identification,
            "email": seller_email,
            "phone": seller_phone,
        } if getattr(invoice, "seller", None) else None,
        "created_by_user": {
            "id": invoice.created_by_user.id,
            "full_name": invoice.created_by_user.full_name,
            "email": invoice.created_by_user.email,
        } if invoice.created_by_user else None,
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
                    "name": item.product.name,
                    "code": item.product.code,
                } if item.product else None,
                "service": {
                    "id": item.service.id,
                    "name": item.service.name,
                    "code": item.service.code,
                } if item.service else None,
            }
            for item in invoice.items
        ] if invoice.items else []
    }


@router.get("/", response_model=ListResponse[InvoiceResponse])
async def get_invoices(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    client_id: Optional[int] = Query(None, description="ID del cliente"),
    status: Optional[InvoiceStatus] = Query(None, description="Estado de la factura"),
    is_paid: Optional[bool] = Query(None, description="Si está pagada"),
    is_overdue: Optional[bool] = Query(None, description="Si está vencida"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de facturas de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    
    # Crear parámetros de búsqueda
    search_params = InvoiceSearch(
        search=search,
        client_id=client_id,
        status=status,
        is_paid=is_paid,
        is_overdue=is_overdue
    )
    
    invoice_service = InvoiceService(db)
    invoices, total = await invoice_service.get_invoices(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + size - 1) // size
    
    # Convertir facturas a respuesta usando la función helper
    invoice_responses = [InvoiceResponse.model_validate(invoice_to_dict(invoice)) for invoice in invoices]
    
    return ListResponse(
        data=invoice_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de facturas obtenida"
    )


@router.get("/{invoice_id}", response_model=DataResponse[InvoiceResponse])
async def get_invoice(
    invoice_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener factura por ID de la empresa del usuario"""
    invoice_service = InvoiceService(db)
    invoice = await invoice_service.get_invoice_by_id(invoice_id, company_id)
    
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Factura no encontrada"
        )
    
    return DataResponse(
        data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
        message="Factura obtenida"
    )


@router.post("/", response_model=DataResponse[InvoiceResponse])
async def create_invoice(
    invoice_data: InvoiceCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva factura en la empresa del usuario"""
    try:
        invoice_service = InvoiceService(db)
        # Se pasa emission_point_id como establishment_id y también como point_emission_id
        invoice = await invoice_service.create_invoice(
            invoice_data, 
            company_id, 
            current_user.id, 
            establishment_id=emission_point_id,
            point_emission_id=emission_point_id
        )
        
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="Factura creada exitosamente"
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


@router.patch("/{invoice_id}/authorization", response_model=DataResponse[InvoiceResponse])
async def update_invoice_authorization(
    invoice_id: int,
    body: InvoiceAuthorizationUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar solo el campo no_authorization de la factura"""
    try:
        invoice_service = InvoiceService(db)
        invoice = await invoice_service.update_invoice_authorization(invoice_id, company_id, body)
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="No de autorización actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/{invoice_id}/signed-xml")
async def get_signed_invoice_xml(
    invoice_id: int,
    cert_password: str = Query(..., min_length=1, description="Contraseña del certificado .p12 (no se almacena)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Generar y descargar el XML firmado (factura_firmada.xml) para un invoice."""
    # 1) Cargar factura completa
    invoice_service = InvoiceService(db)
    invoice = await invoice_service.get_invoice_by_id(invoice_id, company_id)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Factura no encontrada")

    # 2) Preparar dict de datos como emitir.py
    issue_date_str = invoice.issue_date.strftime("%d/%m/%Y")
    data = {
        "issue_date": issue_date_str,
        "discount_amount": str(invoice.discount_amount or 0),
        "subtotal_0": str(invoice.subtotal_0 or 0),
        "total_amount": str(invoice.total_amount or 0),
        "invoice_number": str(invoice.invoice_number),
        "establishment_id": invoice.establishment_id,
        "client": {
            "identification": getattr(invoice.client, "identification", ""),
            "full_name": getattr(invoice.client, "full_name", ""),
            "email": (
                (invoice.client.emails[invoice.client.primary_email_index]
                 if getattr(invoice.client, "emails", None)
                 and isinstance(getattr(invoice.client, "primary_email_index", None), int)
                 and 0 <= getattr(invoice.client, "primary_email_index") < len(invoice.client.emails)
                 else (invoice.client.emails[0] if getattr(invoice.client, "emails", None) else None)
                ) or getattr(invoice.client, "email", "")
            )
        },
        "items": [
            {
                "description": it.description,
                "quantity": str(it.quantity),
                "unit_price": str(it.unit_price),
                "discount_percentage": str(it.discount_percentage or 0),
                "subtotal": str(it.subtotal or 0),
                "iva_amount": str(it.iva_amount or 0),
                "total_amount": str(it.total_amount or 0),
            }
            for it in (invoice.items or [])
        ],
        # Campos opcionales del emisor para infoTributaria
        "issuer_name": None,
        "issuer_ruc": None,
        "issuer_address": None,
        "establishment_address": None,
    }

    # 3) Determinar clave de acceso: usar la existente si ya está; si no, generar
    clave_acceso = getattr(invoice, "access_code", None) or generar_clave_acceso_from_invoice_dict(data)

    # 4) Generar XML en memoria
    xml_bytes = generar_xml_factura_desde_dict(data, clave_acceso)

    # 5) Cargar certificado desde storage y usar contraseña enviada en el request
    cert_bytes = get_certificate_bytes_for_signing(current_user.id)

    # 6) Firmar y devolver como JSON en campo data
    signed_bytes = firmar_xml_bytes(xml_bytes, cert_bytes, cert_password)
    xml_text = signed_bytes.decode("utf-8")
    return DataResponse(data=xml_text, message="XML firmado generado")


@router.put("/{invoice_id}", response_model=DataResponse[InvoiceResponse])
async def update_invoice(
    invoice_id: int,
    invoice_data: InvoiceUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar factura de la empresa del usuario"""
    try:
        invoice_service = InvoiceService(db)
        invoice = await invoice_service.update_invoice(invoice_id, invoice_data, company_id)
        
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="Factura actualizada exitosamente"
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


@router.patch("/{invoice_id}/status", response_model=DataResponse[InvoiceResponse])
async def update_invoice_status(
    invoice_id: int,
    status_data: InvoiceStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar estado de la factura"""
    try:
        invoice_service = InvoiceService(db)
        invoice = await invoice_service.update_invoice_status(invoice_id, status_data, company_id)
        
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="Estado de factura actualizado exitosamente"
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


@router.delete("/{invoice_id}")
async def delete_invoice(
    invoice_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar factura permanentemente de la empresa del usuario"""
    try:
        invoice_service = InvoiceService(db)
        await invoice_service.delete_invoice(invoice_id, company_id)
        
        return DataResponse(
            data=None,
            message="Factura eliminada exitosamente"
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


@router.patch("/{invoice_id}/cancel", response_model=DataResponse[InvoiceResponse])
async def cancel_invoice(
    invoice_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Cancelar factura de la empresa del usuario"""
    try:
        invoice_service = InvoiceService(db)
        invoice = await invoice_service.cancel_invoice(invoice_id, company_id)
        
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="Factura cancelada exitosamente"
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


@router.patch("/{invoice_id}/items/{item_id}", response_model=DataResponse[InvoiceResponse])
async def update_invoice_item(
    invoice_id: int,
    item_id: int,
    item_update: InvoiceItemUpdateRequest,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar item específico de una factura"""
    try:
        # TODO: Implementar actualización de items individuales en el servicio
        # Por ahora, actualizar toda la factura
        invoice_service = InvoiceService(db)
        invoice = await invoice_service.get_invoice_by_id(invoice_id, company_id)
        
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Factura no encontrada"
            )
        
        # Buscar el item específico
        item = next((item for item in invoice.items if item.id == item_id), None)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item de factura no encontrado"
            )
        
        # Actualizar el item
        update_data = item_update.item_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(item, field, value)
        
        await db.commit()
        await db.refresh(invoice)
        
        return DataResponse(
            data=InvoiceResponse.model_validate(invoice_to_dict(invoice)),
            message="Item de factura actualizado exitosamente"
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
