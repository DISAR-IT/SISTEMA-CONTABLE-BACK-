from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_company_context, get_db, require_admin_or_vendedor, get_optional_establishment_context
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.schemas.receivables import (
    AccountReceivableCreate,
    AccountReceivableUpdate,
    AccountReceivableResponse,
    ReceivableScheduleUpdate,
    ClientAccountStatementResponse,
    GroupedReceivableResponse,
    ReceivablesReportResponse,
    ReceivablesReportSearch,
)
from app.models.receivables import AccountsReceivableStatus
from app.models.user import User
from app.services.receivables_service import ReceivablesService

router = APIRouter()


def receivable_to_dict(r):
    return {
        "id": r.id,
        "company_id": r.company_id,
        "point_emission_id": getattr(r, "point_emission_id", None),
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
            "address": getattr(r.client, "address", None),
            "mobile": getattr(r.client, "phone", None),
            "category": getattr(r.client.category, "name", None) if getattr(r.client, "category", None) else None,
        } if getattr(r, "client", None) else None),
        # Del invoice: id, invoice_number, seller_id y seller_name
        "invoice": ({
            "id": getattr(r.invoice, "id", None),
            "invoice_number": getattr(r.invoice, "invoice_number", None),
            "seller_id": getattr(r.invoice, "seller_id", None),
            "seller_name": (
                getattr(r.invoice.seller, "full_name", None) 
                if getattr(r.invoice, "seller", None) 
                else None
            ),
            "category": getattr(r.invoice.category, "name", None) if getattr(r.invoice, "category", None) else None,
            "client_bank_account": ({
                "account_number": getattr(r.invoice.client_bank_account, "account_number", None),
                "account_type": getattr(r.invoice.client_bank_account, "account_type", None),
                "bank_name": (
                    getattr(r.invoice.client_bank_account.bank, "name", None) 
                    if getattr(r.invoice.client_bank_account, "bank", None) 
                    else None
                )
            } if getattr(r.invoice, "client_bank_account", None) else None),
        } if getattr(r, "invoice", None) else None),
        # Sales note (si existe, datos completos)
        "sales_note": ({
            "id": getattr(r.sales_note, "id", None),
            "sales_note_number": getattr(r.sales_note, "sales_note_number", None),
            "total_amount": getattr(r.sales_note, "total_amount", None),
            "status": getattr(r.sales_note, "status", None),
            "seller_id": getattr(r.sales_note, "seller_id", None),
            "seller_name": (
                getattr(r.sales_note.seller, "full_name", None) 
                if getattr(r.sales_note, "seller", None) 
                else None
            ),
        } if getattr(r, "sales_note", None) else None),
        # Asiento contable (si existe)
        "journal": ({
            "id": getattr(r.journal_entry, "id", None),
            "date": getattr(r.journal_entry, "date", None),
            "total_debit": getattr(r.journal_entry, "total_debit", None),
            "total_credit": getattr(r.journal_entry, "total_credit", None),
        } if getattr(r, "journal_entry", None) else None),
        # payment_receipt_description se agregará en el endpoint después de consultar
        "payment_receipt_description": None,
    }


@router.get("/", response_model=ListResponse[AccountReceivableResponse])
async def get_accounts_receivable(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    client_id: Optional[int] = Query(None),
    status: Optional[AccountsReceivableStatus] = Query(None),
    invoice_id: Optional[int] = Query(None),
    sales_note_id: Optional[int] = Query(None, description="ID de la nota de venta para filtrar"),
    fecha_desde: Optional[date] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    from app.models import PaymentReceiptItem, PaymentReceipt
    
    service = ReceivablesService(db)
    items, total = await service.get_accounts_receivable(
        company_id, 
        client_id=client_id, 
        status=status, 
        page=page, 
        size=size, 
        invoice_id=invoice_id,
        sales_note_id=sales_note_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        point_emission_id=emission_point_id
    )
    pages = (total + size - 1) // size
    
    # Obtener los IDs de las cuentas por cobrar
    receivable_ids = [item.id for item in items]
    
    # Consultar los PaymentReceiptItem y PaymentReceipt asociados
    payment_receipt_descriptions = {}
    if receivable_ids:
        payment_items_result = await db.execute(
            select(PaymentReceiptItem, PaymentReceipt)
            .join(PaymentReceipt, PaymentReceiptItem.receipt_id == PaymentReceipt.id)
            .where(PaymentReceiptItem.accounts_receivable_id.in_(receivable_ids))
        )
        payment_items = payment_items_result.all()
        
        # Crear un diccionario con la descripción del payment_receipt por receivable_id
        for payment_item, payment_receipt in payment_items:
            receivable_id = payment_item.accounts_receivable_id
            # Si hay múltiples payment_receipts para la misma receivable, tomar el más reciente
            if receivable_id not in payment_receipt_descriptions:
                payment_receipt_descriptions[receivable_id] = {
                    'description': payment_receipt.description,
                    'created_at': payment_receipt.created_at
                }
            else:
                # Comparar fechas para obtener el más reciente
                existing_date = payment_receipt_descriptions[receivable_id]['created_at']
                if payment_receipt.created_at and existing_date:
                    if payment_receipt.created_at > existing_date:
                        payment_receipt_descriptions[receivable_id] = {
                            'description': payment_receipt.description,
                            'created_at': payment_receipt.created_at
                        }
                elif payment_receipt.created_at:
                    # Si el nuevo tiene fecha pero el existente no, usar el nuevo
                    payment_receipt_descriptions[receivable_id] = {
                        'description': payment_receipt.description,
                        'created_at': payment_receipt.created_at
                    }
    
    # Construir las respuestas con la descripción del payment_receipt
    responses = []
    for item in items:
        item_dict = receivable_to_dict(item)
        # Agregar la descripción del payment_receipt si existe
        if item.id in payment_receipt_descriptions:
            item_dict['payment_receipt_description'] = payment_receipt_descriptions[item.id]['description']
        responses.append(AccountReceivableResponse.model_validate(item_dict))
    
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages)


@router.get("/client-account-statement", response_model=ListResponse[ClientAccountStatementResponse])
async def get_client_account_statement(
    client_id: int = Query(..., description="ID del cliente"),
    fecha_desde: Optional[date] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    only_pending: bool = Query(False, description="Si es True, solo retorna cuentas pendientes de pago"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Obtiene el estado de cuenta del cliente agrupado por factura o nota de venta.
    Agrupa las cuentas por cobrar por factura o nota de venta, mostrando el número total de cuotas
    y el número de cuotas pendientes de pago.
    Soporta tanto facturas (invoices) como notas de venta (sales notes) con desglose por meses.
    """
    from decimal import Decimal
    from collections import defaultdict
    
    service = ReceivablesService(db)
    
    # Obtener todas las cuentas por cobrar del cliente con los filtros aplicados
    receivables = await service.get_client_account_statement(
        company_id=company_id,
        client_id=client_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        only_pending=only_pending
    )
    
    # Agrupar por factura (invoice_id) o sales_note_id
    grouped = defaultdict(list)
    for rec in receivables:
        # Usar invoice_id como clave, o sales_note_id si no hay invoice_id
        key = rec.invoice_id if rec.invoice_id else f"sn_{rec.sales_note_id}" if rec.sales_note_id else f"none_{rec.id}"
        grouped[key].append(rec)
    
    # Construir la respuesta agrupada
    result = []
    for key, installments in grouped.items():
        if not installments:
            continue
        
        # Ordenar cuotas por fecha de vencimiento
        installments.sort(key=lambda x: x.date_due or date.max)
        
        # Calcular totales
        total_amount = sum(Decimal(str(inst.total_amount)) for inst in installments)
        total_balance = sum(Decimal(str(inst.balance or 0)) for inst in installments)
        
        # Contar cuotas pendientes (balance > 0 y status != PAID)
        pending_count = sum(
            1 for inst in installments 
            if inst.balance and Decimal(str(inst.balance)) > 0 and inst.status != AccountsReceivableStatus.PAID
        )
        
        # Contar cuotas cobradas (balance = 0 o status = PAID)
        paid_count = sum(
            1 for inst in installments 
            if (inst.balance is None or Decimal(str(inst.balance or 0)) == 0) or inst.status == AccountsReceivableStatus.PAID
        )
        
        # Calcular valor pagado (suma de total_amount de cuotas pagadas)
        paid_amount = sum(
            Decimal(str(inst.total_amount)) for inst in installments 
            if (inst.balance is None or Decimal(str(inst.balance or 0)) == 0) or inst.status == AccountsReceivableStatus.PAID
        )
        
        # Contar cuotas vencidas (date_due < hoy y balance > 0)
        today = date.today()
        overdue_count = 0
        last_overdue_date = None
        for inst in installments:
            if inst.date_due and inst.date_due < today:
                inst_balance = Decimal(str(inst.balance or 0))
                if inst_balance > 0 and inst.status != AccountsReceivableStatus.PAID:
                    overdue_count += 1
                    if last_overdue_date is None or inst.date_due > last_overdue_date:
                        last_overdue_date = inst.date_due
        
        # Calcular días vencidos de la última cuota vencida
        days_overdue = None
        if last_overdue_date:
            days_overdue = (today - last_overdue_date).days
        
        # Obtener la primera factura para datos comunes
        first_rec = installments[0]
        
        # Fecha de vencimiento de la próxima cuota pendiente
        next_due_date = None
        for inst in installments:
            if inst.balance and Decimal(str(inst.balance)) > 0 and inst.status != AccountsReceivableStatus.PAID:
                next_due_date = inst.date_due
                break
        
        # Construir respuesta agrupada
        grouped_response = {
            "invoice_id": first_rec.invoice_id,
            "sales_note_id": first_rec.sales_note_id,
            "date_issue": first_rec.date_issue,
            "date_due": next_due_date,
            "total_amount": total_amount,
            "total_balance": total_balance,
            "currency": first_rec.currency or "USD",
            "total_installments": len(installments),
            "pending_installments": pending_count,
            "paid_installments": paid_count,
            "overdue_installments": overdue_count,
            "days_overdue": days_overdue,
            "paid_amount": paid_amount,
            "client": ({
                "id": getattr(first_rec.client, "id", None),
                "full_name": getattr(first_rec.client, "full_name", None),
                "business_name": getattr(first_rec.client, "business_name", None),
                "identification": getattr(first_rec.client, "identification", None),
            } if getattr(first_rec, "client", None) else None),
            "invoice": ({
                "id": getattr(first_rec.invoice, "id", None),
                "invoice_number": getattr(first_rec.invoice, "invoice_number", None),
                "seller_id": getattr(first_rec.invoice, "seller_id", None),
                "seller_name": (
                    getattr(first_rec.invoice.seller, "full_name", None) 
                    if getattr(first_rec.invoice, "seller", None) 
                    else None
                ),
                "category": getattr(first_rec.invoice.category, "name", None) if getattr(first_rec.invoice, "category", None) else None,
                "client_bank_account": ({
                    "account_number": getattr(first_rec.invoice.client_bank_account, "account_number", None),
                    "account_type": getattr(first_rec.invoice.client_bank_account, "account_type", None),
                    "bank_name": (
                        getattr(first_rec.invoice.client_bank_account.bank, "name", None) 
                        if getattr(first_rec.invoice.client_bank_account, "bank", None) 
                        else None
                    )
                } if getattr(first_rec.invoice, "client_bank_account", None) else None),
            } if getattr(first_rec, "invoice", None) else None),
            "sales_note": ({
                "id": getattr(first_rec.sales_note, "id", None),
                "sales_note_number": getattr(first_rec.sales_note, "sales_note_number", None),
                "total_amount": getattr(first_rec.sales_note, "total_amount", None),
                "status": getattr(first_rec.sales_note, "status", None),
                "seller_id": getattr(first_rec.sales_note, "seller_id", None),
                "seller_name": (
                    getattr(first_rec.sales_note.seller, "full_name", None) 
                    if getattr(first_rec.sales_note, "seller", None) 
                    else None
                ),
            } if getattr(first_rec, "sales_note", None) else None),
        }
        
        result.append(ClientAccountStatementResponse.model_validate(grouped_response))
    
    # Ordenar por fecha de emisión descendente
    result.sort(key=lambda x: x.date_issue, reverse=True)
    
    return ListResponse(
        data=result,
        total=len(result),
        page=1,
        size=len(result),
        pages=1
    )


@router.get("/grouped", response_model=ListResponse[GroupedReceivableResponse])
async def get_grouped_receivables(
    client_id: Optional[int] = Query(None),
    status: Optional[AccountsReceivableStatus] = Query(None),
    fecha_desde: Optional[date] = Query(None),
    fecha_hasta: Optional[date] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtiene cuentas por cobrar agrupadas por factura, nota de venta o manuales"""
    service = ReceivablesService(db)
    grouped = await service.get_grouped_receivables(
        company_id=company_id,
        client_id=client_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        status=status,
        point_emission_id=emission_point_id
    )
    
    responses = [GroupedReceivableResponse.model_validate(g) for g in grouped]
    return ListResponse(
        data=responses,
        total=len(responses),
        page=1,
        size=len(responses),
        pages=1
    )


@router.get("/report", response_model=ReceivablesReportResponse)
async def get_receivables_report(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=5000, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Búsqueda por nombre de cliente o número de documento"),
    client_id: Optional[int] = Query(None, description="ID del cliente"),
    vendor_id: Optional[int] = Query(None, description="ID del vendedor"),
    issue_date_from: Optional[date] = Query(None, description="Desde fecha de emisión"),
    issue_date_to: Optional[date] = Query(None, description="Hasta fecha de emisión"),
    only_with_balance: bool = Query(False, description="Solo con saldo pendiente"),
    sort_by: Optional[str] = Query(None, description="Campo por el cual ordenar"),
    sort_order: Optional[str] = Query("asc", description="Orden (asc o desc)"),
    fecha_corte: Optional[date] = Query(None, description="Fecha de corte para el reporte (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Genera un reporte detallado de cuentas por cobrar agrupado por documento.
    Incluye cálculos de saldos, cuotas pagadas, cuotas vencidas y días de mora con paginación completa.
    """
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ReceivablesReportSearch(
        search=search,
        client_id=client_id,
        vendor_id=vendor_id,
        issue_date_from=issue_date_from,
        issue_date_to=issue_date_to,
        only_with_balance=only_with_balance,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    service = ReceivablesService(db)
    items, total = await service.get_receivables_report(
        company_id=company_id,
        pagination=pagination,
        search_params=search_params,
        fecha_corte=fecha_corte
    )
    
    pages = (total + size - 1) // size if size > 0 else 1
    
    return ReceivablesReportResponse(
        data=items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Reporte de cuentas por cobrar obtenido exitosamente"
    )


@router.get("/{receivable_id}", response_model=DataResponse[AccountReceivableResponse])
async def get_account_receivable(
    receivable_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = ReceivablesService(db)
    rec = await service.get_account_receivable_by_id(receivable_id, company_id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cuenta por cobrar no encontrada")
    return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)))


@router.post("/", response_model=DataResponse[AccountReceivableResponse])
async def create_account_receivable(
    body: AccountReceivableCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        rec = await service.create_account_receivable(company_id, body, emission_point_id)
        return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)), message="Cuenta por cobrar creada")
    except HTTPException:
        raise
    except Exception as e:
        # Map NotFound/Conflict to appropriate statuses
        detail = str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


@router.put("/{receivable_id}", response_model=DataResponse[AccountReceivableResponse])
async def update_account_receivable(
    receivable_id: int,
    body: AccountReceivableUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = ReceivablesService(db)
        rec = await service.update_account_receivable(receivable_id, company_id, body)
        return DataResponse(data=AccountReceivableResponse.model_validate(receivable_to_dict(rec)), message="Cuenta por cobrar actualizada")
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


@router.get("/invoices/{invoice_id}/installments", response_model=ListResponse[AccountReceivableResponse])
async def get_invoice_installments(
    invoice_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtiene todas las cuotas (installments) de una factura"""
    service = ReceivablesService(db)
    installments = await service.list_by_invoice(company_id, invoice_id)
    responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in installments]
    return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1)


@router.get("/sales-notes/{sales_note_id}/installments", response_model=ListResponse[AccountReceivableResponse])
async def get_sales_note_installments(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtiene todas las cuotas (installments) de una nota de venta"""
    service = ReceivablesService(db)
    installments = await service.list_by_sales_note(company_id, sales_note_id)
    responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in installments]
    return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1)


@router.put("/sales-notes/{sales_note_id}/schedule", response_model=ListResponse[AccountReceivableResponse])
async def update_sales_note_receivable_schedule(
    sales_note_id: int,
    body: ReceivableScheduleUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Actualiza el plan de cuotas de una nota de venta.
    Permite modificar las fechas de vencimiento y montos de las cuotas.
    La suma de los montos debe ser igual al total de la nota de venta.
    """
    try:
        service = ReceivablesService(db)
        updated = await service.update_sales_note_installment_schedule(company_id, sales_note_id, [i.model_dump() for i in body.installments])
        responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in updated]
        return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1, message="Plan de cuotas de nota de venta actualizado")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/invoices/{invoice_id}/installments", response_model=ListResponse[AccountReceivableResponse])
async def get_invoice_installments(
    invoice_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtiene todas las cuotas (installments) de una factura"""
    service = ReceivablesService(db)
    installments = await service.list_by_invoice(company_id, invoice_id)
    responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in installments]
    return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1)


@router.get("/sales-notes/{sales_note_id}/installments", response_model=ListResponse[AccountReceivableResponse])
async def get_sales_note_installments(
    sales_note_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtiene todas las cuotas (installments) de una nota de venta"""
    service = ReceivablesService(db)
    installments = await service.list_by_sales_note(company_id, sales_note_id)
    responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in installments]
    return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1)


@router.put("/sales-notes/{sales_note_id}/schedule", response_model=ListResponse[AccountReceivableResponse])
async def update_sales_note_receivable_schedule(
    sales_note_id: int,
    body: ReceivableScheduleUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """
    Actualiza el plan de cuotas de una nota de venta.
    Permite modificar las fechas de vencimiento y montos de las cuotas.
    La suma de los montos debe ser igual al total de la nota de venta.
    """
    try:
        service = ReceivablesService(db)
        updated = await service.update_sales_note_installment_schedule(company_id, sales_note_id, [i.model_dump() for i in body.installments])
        responses = [AccountReceivableResponse.model_validate(receivable_to_dict(r)) for r in updated]
        return ListResponse(data=responses, total=len(responses), page=1, size=len(responses), pages=1, message="Plan de cuotas de nota de venta actualizado")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


