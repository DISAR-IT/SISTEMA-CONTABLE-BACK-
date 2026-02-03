from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_company_context, get_db, require_admin_or_vendedor, get_establishment_context, get_optional_establishment_context
from app.schemas.common import DataResponse, ListResponse
from app.schemas.bill_payment import (
    BillPaymentCreate,
    BillPaymentUpdate,
    BillPaymentResponse,
    BillPaymentItemResponse,
    BillPaymentMethodResponse,
    BillPaymentListResponse,
)
from app.schemas.payables import AccountPayableResponse
from app.models.user import User
from app.models.payables import AccountsPayableStatus
from app.services.bill_payment_service import BillPaymentService
from app.services.payables_service import PayablesService

router = APIRouter()


def payment_to_dict(payment):
    """Convertir pago a diccionario con datos enriquecidos"""
    return {
        "id": payment.id,
        "payment_number": str(payment.id).zfill(9),
        "company_id": payment.company_id,
        "supplier_id": payment.supplier_id,
        "date": payment.date,
        "description": payment.description,
        "total_amount": payment.total_amount,
        "created_at": payment.created_at,
        "updated_at": payment.updated_at,
        # Proveedor enriquecido
        "supplier": ({
            "id": getattr(payment.supplier, "id", None),
            "full_name": getattr(payment.supplier, "full_name", None),
            "business_name": getattr(payment.supplier, "business_name", None),
            "identification": getattr(payment.supplier, "identification", None),
        } if getattr(payment, "supplier", None) else None),
        # Items enriquecidos
        "items": [
            {
                "id": item.id,
                "bill_payment_id": item.bill_payment_id,
                "accounts_payable_id": item.accounts_payable_id,
                "amount": item.amount,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
                "payable": ({
                    "id": getattr(item.payable, "id", None),
                    "total_amount": getattr(item.payable, "total_amount", None),
                    "balance": getattr(item.payable, "balance", None),
                    "status": getattr(item.payable, "status", None),
                    "date_due": getattr(item.payable, "date_due", None),
                    "purchase": ({
                        "id": getattr(item.payable.purchase, "id", None),
                        "invoice_number": getattr(item.payable.purchase, "invoice_number", None),
                    } if getattr(item.payable, "purchase", None) else None),
                } if getattr(item, "payable", None) else None),
            }
            for item in getattr(payment, "items", [])
        ],
        # Methods enriquecidos
        "methods": [
            {
                "id": method.id,
                "bill_payment_id": method.bill_payment_id,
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
            for method in getattr(payment, "methods", [])
        ],
    }


@router.post("/", response_model=DataResponse[BillPaymentResponse])
async def create_bill_payment(
    body: BillPaymentCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo pago a proveedor"""
    try:
        service = BillPaymentService(db)
        payment = await service.create(company_id, body, emission_point_id)
        return DataResponse(
            data=BillPaymentResponse.model_validate(payment_to_dict(payment)),
            message="Pago a proveedor creado exitosamente"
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


@router.get("/", response_model=ListResponse[BillPaymentListResponse])
async def list_bill_payments(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    supplier_id: Optional[int] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Listar pagos a proveedores con paginación
    
    Retorna información completa con estructura similar a la tabla de pagos:
    - Número del pago
    - Proveedor e identificación
    - Fecha del pago
    - Estado (Procesado)
    - Compras: facturas de compra pagadas
    - Pagos: descripción y métodos de pago
    - Montos: pago, retenciones y total
    """
    from decimal import Decimal
    
    def format_amount(amount: Decimal) -> str:
        """Formatea un monto con separadores de miles"""
        amount_float = float(amount)
        return f"{amount_float:,.2f}"
    
    service = BillPaymentService(db)
    items, total = await service.list(
        company_id, 
        supplier_id=supplier_id, 
        page=page, 
        size=size,
        emission_point_id=emission_point_id
    )
    pages = (total + size - 1) // size
    
    # Convertir a formato completo para el listado
    responses = []
    for item in items:
        supplier = item.supplier
        supplier_name = ""
        if supplier:
            # Usar business_name si existe, similar a PaymentReceipt logic adapted
            if supplier.business_name:
                supplier_name = supplier.business_name
            else:
                supplier_name = supplier.full_name or ""
        
        # Formatear identificación
        supplier_identification = ""
        if supplier and supplier.identification:
            prefix = "RUC" if len(supplier.identification) == 13 else "Ced"
            supplier_identification = f"{prefix}-{supplier.identification}"
        
        # Formatear compras (facturas de compra)
        compras_lines = []
        for payment_item in item.items:
            if payment_item.payable:
                payable = payment_item.payable
                amount = payment_item.amount
                amount_formatted = format_amount(amount)
                
                # Verificar si tiene factura (compra)
                if payable.purchase:
                    purchase = payable.purchase
                    invoice_number = purchase.invoice_number or ""
                    # Podríamos agregar secuencial si el purchase_number es complejo
                    compras_lines.append(f"FAC - {invoice_number} - $ {amount_formatted}")
        
        compras_str = "\n".join(compras_lines) if compras_lines else ""
        
        # Formatear pagos (description + métodos de pago)
        pagos_lines = []
        
        # Agregar description si existe (como primera línea)
        if item.description:
            pagos_lines.append(item.description)
        
        # Agregar métodos de pago
        for method in item.methods:
            method_parts = []
            
            # Código de la forma de pago
            if method.payment_form:
                payment_form_code = method.payment_form.code or ""
                method_parts.append(payment_form_code)
            else:
                method_parts.append("CTA")
            
            # Referencia (número de cuenta bancaria o ID)
            reference = ""
            if method.bank_account:
                if method.bank_account.account_number:
                    reference = method.bank_account.account_number
                elif method.bank_account.bank_name:
                    reference = str(method.id)
            else:
                reference = str(method.id)
            
            # Solo agregar referencia si existe
            if reference:
                method_parts.append(reference)
            
            # Monto formateado
            amount_formatted = format_amount(method.amount)
            method_parts.append(f"$ {amount_formatted}")
            
            pagos_lines.append(" - ".join(method_parts))
        
        pagos_str = "\n".join(pagos_lines) if pagos_lines else ""
        
        responses.append(BillPaymentListResponse(
            numero=item.id,
            proveedor=supplier_name,
            identificacion=supplier_identification,
            fecha=item.date,
            estado="Procesado",
            compras=compras_str,
            pagos=pagos_str,
            pago_amount=item.total_amount,
            retenciones_amount=Decimal("0.00"),
            total_amount=item.total_amount,
            usuario_procesa=None
        ))
    
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages
    )


@router.get("/available-payables", response_model=ListResponse[AccountPayableResponse])
async def get_available_payables(
    supplier_id: int = Query(..., description="ID del proveedor"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener cuentas por pagar disponibles (no pagadas) para un proveedor
    
    Retorna solo las cuentas por pagar que tienen balance > 0 y status != PAID.
    Esto permite identificar cuáles cuentas ya están pagadas al crear un pago.
    """
    # Assuming PayablesService has logic or we use PayablesService to list
    # Need to import receivable_to_dict equivalent for payable.
    # Check payables.py schema does not seem to have 'payable_to_dict' helper exported.
    # I can rely on ORM -> Pydantic automatic conversion if schema permits, OR create a helper.
    # Let's check schemas/payables.py content if I have it.
    
    # Actually, PayablesService.get_accounts_payable returns AccountPayable objects.
    # AccountPayableResponse should handle it if from_attributes=True.
    
    # Note: AccountPayableResponse in schemas/payables.py might be complex.
    # Let's check schemas/payables.py
    
    payables_service = PayablesService(db)
    
    items, total = await payables_service.get_accounts_payable(
        company_id=company_id,
        supplier_id=supplier_id,
        status=None,
        page=1,
        size=1000  # Obtener todas para filtrar
    )
    
    # Filtrar solo las que tienen balance > 0 (disponibles para pago)
    available_items = [
        item for item in items 
        if item.balance and item.balance > 0 and item.status != AccountsPayableStatus.PAID
    ]
    
    # Ordenar por fecha de vencimiento
    available_items.sort(key=lambda x: (x.date_due, x.id))
    
    responses = [
        AccountPayableResponse.model_validate(item) 
        for item in available_items
    ]
    
    return ListResponse(
        data=responses,
        total=len(responses),
        page=1,
        size=len(responses),
        pages=1
    )


@router.get("/{payment_id}", response_model=DataResponse[BillPaymentResponse])
async def get_bill_payment(
    payment_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener pago de proveedor por ID"""
    service = BillPaymentService(db)
    payment = await service.get_by_id(payment_id, company_id)
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pago no encontrado"
        )
    return DataResponse(
        data=BillPaymentResponse.model_validate(payment_to_dict(payment))
    )


@router.put("/{payment_id}", response_model=DataResponse[BillPaymentResponse])
async def update_bill_payment(
    payment_id: int,
    body: BillPaymentUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar pago de proveedor (solo descripción y formas de pago)"""
    try:
        service = BillPaymentService(db)
        payment = await service.update(payment_id, company_id, body)
        return DataResponse(
            data=BillPaymentResponse.model_validate(payment_to_dict(payment)),
            message="Pago actualizado exitosamente"
        )
    except HTTPException:
        raise
    except Exception as e:
        detail = str(e)
        if "no encontrado" in detail.lower() or "not found" in detail.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


@router.delete("/{payment_id}", response_model=DataResponse[bool])
async def delete_bill_payment(
    payment_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar pago de proveedor y revertir cambios en CxP"""
    try:
        service = BillPaymentService(db)
        await service.delete(payment_id, company_id)
        return DataResponse(
            data=True,
            message="Pago eliminado exitosamente"
        )
    except HTTPException:
        raise
    except Exception as e:
        detail = str(e)
        if "no encontrado" in detail.lower() or "not found" in detail.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
