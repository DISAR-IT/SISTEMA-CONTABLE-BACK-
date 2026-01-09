from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_db, get_company_context, get_optional_establishment_context
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.purchase_settlement import (
    PurchaseSettlementCreate, PurchaseSettlementUpdate, PurchaseSettlementResponse,
    PurchaseSettlementSearch, PurchaseSettlementStatusUpdate, PurchaseSettlementAuthorizationUpdate
)
from app.models.invoice import InvoiceStatus
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.purchase_settlement_service import PurchaseSettlementService

router = APIRouter()


def settlement_to_dict(settlement):
    return {
        "id": settlement.id,
        "company_id": settlement.company_id,
        "invoice_number": settlement.invoice_number,
        "supplier_id": settlement.supplier_id,
        "supplier_name": (getattr(settlement.supplier, "full_name", None) or getattr(settlement.supplier, "business_name", None)) if getattr(settlement, "supplier", None) else None,
        "establishment_id": settlement.establishment_id,
        "created_by_user_id": settlement.created_by_user_id,
        "issue_date": settlement.issue_date,
        "due_date": settlement.due_date,
        "payment_date": settlement.payment_date,
        "no_authorization": getattr(settlement, "no_authorization", None),
        "subtotal_15": settlement.subtotal_15,
        "subtotal_5": settlement.subtotal_5,
        "subtotal_0": settlement.subtotal_0,
        "subtotal_objeto": settlement.subtotal_objeto,
        "subtotal_exento": settlement.subtotal_exento,
        "iva_amount_15": settlement.iva_amount_15,
        "iva_amount_5": settlement.iva_amount_5,
        "ice_amount": settlement.ice_amount,
        "irbpnr_amount": settlement.irbpnr_amount,
        "discount_amount": settlement.discount_amount,
        "total_amount": settlement.total_amount,
        "status": settlement.status,
        "payment_method": settlement.payment_method,
        "notes": settlement.notes,
        "terms_conditions": settlement.terms_conditions,
        "created_at": settlement.created_at,
        "updated_at": settlement.updated_at,
        "supplier": {
            "id": settlement.supplier.id,
            "full_name": settlement.supplier.full_name,
            "business_name": settlement.supplier.business_name,
            "identification": settlement.supplier.identification,
            "email": settlement.supplier.email,
            "phone": settlement.supplier.phone,
        } if settlement.supplier else None,
        "created_by_user": {
            "id": settlement.created_by_user.id,
            "full_name": settlement.created_by_user.full_name,
            "email": settlement.created_by_user.email,
        } if settlement.created_by_user else None,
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
            for item in settlement.items
        ] if settlement.items else []
    }


@router.get("/", response_model=ListResponse[PurchaseSettlementResponse])
async def get_purchase_settlements(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    supplier_id: Optional[int] = Query(None, description="ID del proveedor"),
    status: Optional[InvoiceStatus] = Query(None, description="Estado"),
    is_paid: Optional[bool] = Query(None, description="Si está pagada"),
    is_overdue: Optional[bool] = Query(None, description="Si está vencida"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = PurchaseSettlementSearch(
        search=search,
        supplier_id=supplier_id,
        status=status,
        is_paid=is_paid,
        is_overdue=is_overdue
    )
    service = PurchaseSettlementService(db)
    settlements, total = await service.get_purchase_settlements(company_id, pagination, search_params, point_emission_id)
    pages = (total + size - 1) // size
    responses = [PurchaseSettlementResponse.model_validate(settlement_to_dict(s)) for s in settlements]
    return ListResponse(data=responses, total=total, page=page, size=size, pages=pages, message="Lista de liquidaciones obtenida")


@router.get("/{settlement_id}", response_model=DataResponse[PurchaseSettlementResponse])
async def get_purchase_settlement(
    settlement_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PurchaseSettlementService(db)
    settlement = await service.get_purchase_settlement_by_id(settlement_id, company_id)
    if not settlement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Liquidación no encontrada")
    return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="Liquidación obtenida")


@router.post("/", response_model=DataResponse[PurchaseSettlementResponse])
async def create_purchase_settlement(
    body: PurchaseSettlementCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        settlement = await service.create_purchase_settlement(body, company_id, current_user.id, point_emission_id)
        return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="Liquidación creada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{settlement_id}/authorization", response_model=DataResponse[PurchaseSettlementResponse])
async def update_purchase_settlement_authorization(
    settlement_id: int,
    body: PurchaseSettlementAuthorizationUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        settlement = await service.update_purchase_settlement_authorization(settlement_id, company_id, body)
        return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="No de autorización actualizado exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error interno del servidor al actualizar la liquidación")


@router.put("/{settlement_id}", response_model=DataResponse[PurchaseSettlementResponse])
async def update_purchase_settlement(
    settlement_id: int,
    body: PurchaseSettlementUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        settlement = await service.update_purchase_settlement(settlement_id, body, company_id)
        return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="Liquidación actualizada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{settlement_id}/status", response_model=DataResponse[PurchaseSettlementResponse])
async def update_purchase_settlement_status(
    settlement_id: int,
    body: PurchaseSettlementStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        settlement = await service.update_purchase_settlement_status(settlement_id, body, company_id)
        return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="Estado de liquidación actualizado exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{settlement_id}")
async def delete_purchase_settlement(
    settlement_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        await service.delete_purchase_settlement(settlement_id, company_id)
        return DataResponse(data=None, message="Liquidación eliminada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{settlement_id}/cancel", response_model=DataResponse[PurchaseSettlementResponse])
async def cancel_purchase_settlement(
    settlement_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseSettlementService(db)
        settlement = await service.cancel_purchase_settlement(settlement_id, company_id)
        return DataResponse(data=PurchaseSettlementResponse.model_validate(settlement_to_dict(settlement)), message="Liquidación cancelada exitosamente")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


