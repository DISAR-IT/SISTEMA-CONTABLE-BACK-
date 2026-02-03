from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.purchase import (
    PurchaseCreate, PurchaseUpdate, PurchaseResponse, PurchaseSearch, PurchaseStatusUpdate
)
from app.models.purchase import PurchaseStatus
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.purchase_service import PurchaseService

router = APIRouter()


def purchase_to_dict(purchase):
    """Convertir compra a diccionario para la respuesta"""
    def pick_primary(items, idx):
        if not items: return None
        if isinstance(idx, int) and 0 <= idx < len(items): return items[idx]
        return items[0]
    
    # Helper for supplier email/phone if arrays
    # Assuming attributes exist based on other models, but Supplier might be simpler.
    # Checking Supplier model earlier: phone, email are just strings.
    
    return {
        "id": purchase.id,
        "company_id": purchase.company_id,
        "invoice_number": purchase.invoice_number,
        "supplier_id": purchase.supplier_id,
        "category_id": getattr(purchase, "category_id", None),
        "credit_type_id": getattr(purchase, "credit_type_id", None),
        "payment_form_id": getattr(purchase, "payment_form_id", None),
        
        "category": ({
            "id": getattr(purchase.category, "id", None),
            "name": getattr(purchase.category, "name", None),
        } if getattr(purchase, "category", None) else None),
        "credit_type": ({
            "id": getattr(purchase.credit_type, "id", None),
            "name": getattr(purchase.credit_type, "name", None),
        } if getattr(purchase, "credit_type", None) else None),
        "payment_form": ({
            "id": getattr(purchase.payment_form, "id", None),
            "name": getattr(purchase.payment_form, "name", None),
        } if getattr(purchase, "payment_form", None) else None),
        
        "establishment_id": purchase.establishment_id,
        "created_by_user_id": purchase.created_by_user_id,
        "issue_date": purchase.issue_date,
        "due_date": purchase.due_date,
        "payment_date": purchase.payment_date,
        "authorization_number": getattr(purchase, "authorization_number", None),
        
        # Subtotales e impuestos
        "subtotal_15": purchase.subtotal_15,
        "subtotal_5": purchase.subtotal_5,
        "subtotal_0": purchase.subtotal_0,
        "subtotal_objeto": purchase.subtotal_objeto,
        "subtotal_exento": purchase.subtotal_exento,
        
        "iva_amount_15": purchase.iva_amount_15,
        "iva_amount_5": purchase.iva_amount_5,
        "ice_amount": purchase.ice_amount,
        "irbpnr_amount": purchase.irbpnr_amount,
        
        "discount_amount": purchase.discount_amount,
        "total_amount": purchase.total_amount,
        "status": purchase.status,
        "notes": purchase.notes,
        "terms_conditions": purchase.terms_conditions,
        "created_at": purchase.created_at,
        "updated_at": purchase.updated_at,
        
        "supplier": {
            "id": purchase.supplier.id,
            "full_name": purchase.supplier.full_name,
            "identification": purchase.supplier.identification,
            "email": purchase.supplier.email,
            "phone": purchase.supplier.phone,
        } if purchase.supplier else None,
        
        "created_by_user": {
            "id": purchase.created_by_user.id,
            "full_name": purchase.created_by_user.full_name,
            "email": purchase.created_by_user.email,
        } if purchase.created_by_user else None,
        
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
                "is_transit": item.is_transit,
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
                "warehouse_id": item.warehouse_id,
                "warehouse": {
                    "id": item.warehouse.id,
                    "name": item.warehouse.name,
                } if item.warehouse else None,
            }
            for item in purchase.items
        ] if purchase.items else []
    }


@router.get("/", response_model=ListResponse[PurchaseResponse])
async def get_purchases(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    supplier_id: Optional[int] = Query(None),
    status: Optional[PurchaseStatus] = Query(None),
    is_transit: Optional[bool] = Query(None),
    issue_date_from: Optional[str] = Query(None), # str for date parsing if needed or let fastapi handle date
    issue_date_to: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size, search=search)
    
    # Simple parse for dates if they come as strings, but better typed as date in Query
    # For now relying on Pydantic/FastAPI conversion if passed as YYYY-MM-DD
    
    search_params = PurchaseSearch(
        search=search,
        supplier_id=supplier_id,
        status=status,
        is_transit=is_transit
    )
    
    service = PurchaseService(db)
    purchases, total = await service.get_purchases(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + size - 1) // size
    responses = [PurchaseResponse.model_validate(purchase_to_dict(p)) for p in purchases]
    
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de compras obtenida"
    )


@router.get("/{purchase_id}", response_model=DataResponse[PurchaseResponse])
async def get_purchase(
    purchase_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PurchaseService(db)
    purchase = await service.get_purchase_by_id(purchase_id, company_id)
    
    if not purchase:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compra no encontrada")
    
    return DataResponse(
        data=PurchaseResponse.model_validate(purchase_to_dict(purchase)),
        message="Compra obtenida"
    )


@router.post("/", response_model=DataResponse[PurchaseResponse])
async def create_purchase(
    data: PurchaseCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseService(db)
        # Assuming emission_point_id is the desired point.
        purchase = await service.create_purchase(
            data, 
            company_id, 
            current_user.id, 
            establishment_id=emission_point_id, # Or data.establishment_id if provided/overridden
            point_emission_id=emission_point_id
        )
        return DataResponse(
            data=PurchaseResponse.model_validate(purchase_to_dict(purchase)),
            message="Compra creada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/{purchase_id}", response_model=DataResponse[PurchaseResponse])
async def update_purchase(
    purchase_id: int,
    data: PurchaseUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseService(db)
        purchase = await service.update_purchase(purchase_id, data, company_id)
        return DataResponse(
            data=PurchaseResponse.model_validate(purchase_to_dict(purchase)),
            message="Compra actualizada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{purchase_id}/status", response_model=DataResponse[PurchaseResponse])
async def update_purchase_status(
    purchase_id: int,
    status_data: PurchaseStatusUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseService(db)
        purchase = await service.update_purchase_status(purchase_id, status_data, company_id)
        return DataResponse(
            data=PurchaseResponse.model_validate(purchase_to_dict(purchase)),
            message=f"Estado de compra actualizado a {purchase.status}"
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{purchase_id}")
async def delete_purchase(
    purchase_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PurchaseService(db)
        await service.delete_purchase(purchase_id, company_id)
        return DataResponse(
            data=None,
            message="Compra eliminada exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
