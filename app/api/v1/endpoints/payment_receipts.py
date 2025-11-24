from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_company_context, get_db, require_admin_or_vendedor
from app.schemas.common import DataResponse, ListResponse
from app.schemas.payment_receipt import (
    PaymentReceiptCreate,
    PaymentReceiptUpdate,
    PaymentReceiptResponse,
    PaymentReceiptItemResponse,
    PaymentReceiptMethodResponse,
)
from app.models.user import User
from app.services.payment_receipt_service import PaymentReceiptService

router = APIRouter()


def receipt_to_dict(receipt):
    """Convertir recibo a diccionario con datos enriquecidos"""
    return {
        "id": receipt.id,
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
                "client_bank_account_id": method.client_bank_account_id,
                "created_at": method.created_at,
                "updated_at": method.updated_at,
                "payment_form": ({
                    "id": getattr(method.payment_form, "id", None),
                    "code": getattr(method.payment_form, "code", None),
                    "name": getattr(method.payment_form, "name", None),
                } if getattr(method, "payment_form", None) else None),
                "client_bank_account": ({
                    "id": getattr(method.client_bank_account, "id", None),
                    "account_number": getattr(method.client_bank_account, "account_number", None),
                    "account_type": getattr(method.client_bank_account, "account_type", None),
                    "bank": ({
                        "id": getattr(method.client_bank_account.bank, "id", None),
                        "name": getattr(method.client_bank_account.bank, "name", None),
                    } if getattr(method.client_bank_account, "bank", None) else None),
                } if getattr(method, "client_bank_account", None) else None),
            }
            for method in getattr(receipt, "methods", [])
        ],
    }


@router.post("/", response_model=DataResponse[PaymentReceiptResponse])
async def create_payment_receipt(
    body: PaymentReceiptCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo recibo de cobro"""
    try:
        service = PaymentReceiptService(db)
        receipt = await service.create(company_id, body)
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


@router.get("/", response_model=ListResponse[PaymentReceiptResponse])
async def list_payment_receipts(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    client_id: Optional[int] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Listar recibos de cobro con paginación"""
    service = PaymentReceiptService(db)
    items, total = await service.list(company_id, client_id=client_id, page=page, size=size)
    pages = (total + size - 1) // size
    responses = [PaymentReceiptResponse.model_validate(receipt_to_dict(item)) for item in items]
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages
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
    """Actualizar recibo de cobro (solo campos básicos)"""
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

