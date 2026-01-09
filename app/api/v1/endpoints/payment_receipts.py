from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_company_context, get_db, require_admin_or_vendedor, get_establishment_context, get_optional_establishment_context
from app.schemas.common import DataResponse, ListResponse
from app.schemas.payment_receipt import (
    PaymentReceiptCreate,
    PaymentReceiptUpdate,
    PaymentReceiptResponse,
    PaymentReceiptItemResponse,
    PaymentReceiptMethodResponse,
    PaymentReceiptListResponse,
)
from app.schemas.receivables import AccountReceivableResponse
from app.models.user import User
from app.models.receivables import AccountsReceivableStatus
from app.services.payment_receipt_service import PaymentReceiptService
from app.services.receivables_service import ReceivablesService

router = APIRouter()


def receipt_to_dict(receipt):
    """Convertir recibo a diccionario con datos enriquecidos"""
    return {
        "id": receipt.id,
        "receipt_number": str(receipt.id).zfill(9),
        "company_id": receipt.company_id,
        "client_id": receipt.client_id,
        "date": receipt.date,
        "description": receipt.description,
        "total_amount": receipt.total_amount,
        "created_at": receipt.created_at,
        "updated_at": receipt.updated_at,
        # Cliente enriquecido
        "client": ({
            "id": getattr(receipt.client, "id", None),
            "full_name": getattr(receipt.client, "full_name", None),
            "business_name": getattr(receipt.client, "business_name", None),
            "identification": getattr(receipt.client, "identification", None),
        } if getattr(receipt, "client", None) else None),
        # Items enriquecidos
        "items": [
            {
                "id": item.id,
                "receipt_id": item.receipt_id,
                "accounts_receivable_id": item.accounts_receivable_id,
                "amount": item.amount,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
                "receivable": ({
                    "id": getattr(item.receivable, "id", None),
                    "total_amount": getattr(item.receivable, "total_amount", None),
                    "balance": getattr(item.receivable, "balance", None),
                    "status": getattr(item.receivable, "status", None),
                    "date_due": getattr(item.receivable, "date_due", None),
                    "invoice": ({
                        "id": getattr(item.receivable.invoice, "id", None),
                        "invoice_number": getattr(item.receivable.invoice, "invoice_number", None),
                    } if getattr(item.receivable, "invoice", None) else None),
                } if getattr(item, "receivable", None) else None),
            }
            for item in getattr(receipt, "items", [])
        ],
        # Methods enriquecidos
        "methods": [
            {
                "id": method.id,
                "receipt_id": method.receipt_id,
                "amount": method.amount,
                "payment_form_id": method.payment_form_id,
                "bank_account_id": method.bank_account_id,
                "created_at": method.created_at,
                "updated_at": method.updated_at,
                "payment_form": ({
                    "id": getattr(method.payment_form, "id", None),
                    "code": getattr(method.payment_form, "code", None),
                    "name": getattr(method.payment_form, "name", None),
                } if getattr(method, "payment_form", None) else None),
                "bank_account": ({
                    "id": getattr(method.bank_account, "id", None),
                    "account_number": getattr(method.bank_account, "account_number", None),
                    "account_type": getattr(method.bank_account, "type", None),
                    "bank_name": getattr(method.bank_account, "bank_name", None),
                } if getattr(method, "bank_account", None) else None),
            }
            for method in getattr(receipt, "methods", [])
        ],
    }


@router.post("/", response_model=DataResponse[PaymentReceiptResponse])
async def create_payment_receipt(
    body: PaymentReceiptCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo recibo de cobro"""
    try:
        service = PaymentReceiptService(db)
        receipt = await service.create(company_id, body, emission_point_id)
        return DataResponse(
            data=PaymentReceiptResponse.model_validate(receipt_to_dict(receipt)),
            message="Recibo de cobro creado exitosamente"
        )
    except HTTPException:
        raise
    except Exception as e:
        detail = str(e)
        if "no encontrado" in detail.lower() or "not found" in detail.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
        if "conflict" in detail.lower() or "excede" in detail.lower() or "debe ser igual" in detail.lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


@router.get("/", response_model=ListResponse[PaymentReceiptListResponse])
async def list_payment_receipts(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    client_id: Optional[int] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Listar recibos de cobro con paginación
    
    Retorna información completa con estructura similar a la tabla de cobros:
    - Número del recibo
    - Cliente e identificación
    - Fecha del recibo
    - Estado (Procesado)
    - Ventas: facturas y notas de venta cobradas
    - Cobros: descripción y métodos de pago
    - Montos: cobro, retenciones y total
    """
    from decimal import Decimal
    
    def format_amount(amount: Decimal) -> str:
        """Formatea un monto con separadores de miles"""
        amount_float = float(amount)
        return f"{amount_float:,.2f}"
    
    service = PaymentReceiptService(db)
    items, total = await service.list(
        company_id, 
        client_id=client_id, 
        page=page, 
        size=size,
        emission_point_id=emission_point_id
    )
    pages = (total + size - 1) // size
    
    # Convertir a formato completo para el listado
    responses = []
    for item in items:
        client = item.client
        client_name = ""
        if client:
            # Usar business_name si es persona jurídica, sino full_name
            if client.business_name:
                client_name = client.business_name
            else:
                client_name = client.full_name or ""
        
        # Formatear identificación con prefijo "Ced-" si existe
        client_identification = ""
        if client and client.identification:
            client_identification = f"Ced-{client.identification}"
        
        # Formatear ventas (facturas y notas de venta)
        ventas_lines = []
        for receipt_item in item.items:
            if receipt_item.receivable:
                receivable = receipt_item.receivable
                amount = receipt_item.amount
                amount_formatted = format_amount(amount)
                
                # Verificar si tiene factura
                if receivable.invoice:
                    invoice = receivable.invoice
                    invoice_number = invoice.invoice_number or ""
                    ventas_lines.append(f"FAC - {invoice_number} - $ {amount_formatted}")
                
                # Verificar si tiene nota de venta
                if receivable.sales_note:
                    sales_note = receivable.sales_note
                    sales_note_number = sales_note.sales_note_number or ""
                    ventas_lines.append(f"N/V - {sales_note_number} - $ {amount_formatted}")
        
        ventas_str = "\n".join(ventas_lines) if ventas_lines else ""
        
        # Formatear cobros (description + métodos de pago)
        cobros_lines = []
        
        # Agregar description si existe (como primera línea)
        if item.description:
            cobros_lines.append(item.description)
        
        # Agregar métodos de pago
        for method in item.methods:
            method_parts = []
            
            # Código de la forma de pago
            if method.payment_form:
                payment_form_code = method.payment_form.code or ""
                method_parts.append(payment_form_code)
            else:
                method_parts.append("CTA")  # Por defecto "CTA" si no hay forma de pago
            
            # Referencia (número de cuenta bancaria o número de transacción)
            reference = ""
            if method.bank_account:
                if method.bank_account.account_number:
                    reference = method.bank_account.account_number
                elif method.bank_account.bank_name:
                    # Si no hay número de cuenta, usar ID del método como referencia
                    reference = str(method.id)
            else:
                # Si no hay cuenta bancaria, usar el ID del método como referencia
                reference = str(method.id)
            
            # Solo agregar referencia si existe
            if reference:
                method_parts.append(reference)
            
            # Monto formateado
            amount_formatted = format_amount(method.amount)
            method_parts.append(f"$ {amount_formatted}")
            
            cobros_lines.append(" - ".join(method_parts))
        
        cobros_str = "\n".join(cobros_lines) if cobros_lines else ""
        
        responses.append(PaymentReceiptListResponse(
            numero=item.id,
            cliente=client_name,
            identificacion=client_identification,
            fecha=item.date,
            estado="Procesado",
            ventas=ventas_str,
            cobros=cobros_str,
            cobro_amount=item.total_amount,
            retenciones_amount=Decimal("0.00"),
            total_amount=item.total_amount,
            usuario_procesa=None  # No hay campo de usuario en el modelo actual
        ))
    
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages
    )


@router.get("/available-receivables", response_model=ListResponse[AccountReceivableResponse])
async def get_available_receivables(
    client_id: int = Query(..., description="ID del cliente"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener cuentas por cobrar disponibles (no pagadas) para un cliente
    
    Retorna solo las cuentas por cobrar que tienen balance > 0 y status != PAID.
    Esto permite identificar cuáles cuentas ya están pagadas al crear un recibo de cobro.
    """
    from app.api.v1.endpoints.receivables import receivable_to_dict
    
    receivables_service = ReceivablesService(db)
    
    # Obtener todas las cuentas por cobrar del cliente
    # Filtrar solo las que tienen balance > 0 (no están completamente pagadas)
    items, total = await receivables_service.get_accounts_receivable(
        company_id=company_id,
        client_id=client_id,
        status=None,  # No filtrar por status aquí, lo haremos manualmente
        page=1,
        size=1000  # Obtener todas para filtrar
    )
    
    # Filtrar solo las que tienen balance > 0 (disponibles para cobro)
    available_items = [
        item for item in items 
        if item.balance and item.balance > 0 and item.status != AccountsReceivableStatus.PAID
    ]
    
    # Ordenar por fecha de vencimiento
    available_items.sort(key=lambda x: (x.date_due, x.id))
    
    responses = [
        AccountReceivableResponse.model_validate(receivable_to_dict(item)) 
        for item in available_items
    ]
    
    return ListResponse(
        data=responses,
        total=len(responses),
        page=1,
        size=len(responses),
        pages=1
    )


@router.get("/{receipt_id}", response_model=DataResponse[PaymentReceiptResponse])
async def get_payment_receipt(
    receipt_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener recibo de cobro por ID"""
    service = PaymentReceiptService(db)
    receipt = await service.get_by_id(receipt_id, company_id)
    if not receipt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recibo de cobro no encontrado"
        )
    return DataResponse(
        data=PaymentReceiptResponse.model_validate(receipt_to_dict(receipt))
    )


@router.put("/{receipt_id}", response_model=DataResponse[PaymentReceiptResponse])
async def update_payment_receipt(
    receipt_id: int,
    body: PaymentReceiptUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar recibo de cobro (solo descripción y formas de pago)"""
    try:
        service = PaymentReceiptService(db)
        receipt = await service.update(receipt_id, company_id, body)
        return DataResponse(
            data=PaymentReceiptResponse.model_validate(receipt_to_dict(receipt)),
            message="Recibo de cobro actualizado exitosamente"
        )
    except HTTPException:
        raise
    except Exception as e:
        detail = str(e)
        if "no encontrado" in detail.lower() or "not found" in detail.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


@router.delete("/{receipt_id}", response_model=DataResponse[bool])
async def delete_payment_receipt(
    receipt_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar recibo de cobro y revertir cambios en CxC"""
    try:
        service = PaymentReceiptService(db)
        await service.delete(receipt_id, company_id)
        return DataResponse(
            data=True,
            message="Recibo de cobro eliminado exitosamente"
        )
    except HTTPException:
        raise
    except Exception as e:
        detail = str(e)
        if "no encontrado" in detail.lower() or "not found" in detail.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)

