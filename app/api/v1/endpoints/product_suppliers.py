from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.product import ProductSupplierCreate, ProductSupplierUpdate, ProductSupplierResponse
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.product_supplier_service import ProductSupplierService


router = APIRouter()


@router.get("/", response_model=ListResponse[ProductSupplierResponse])
async def get_product_suppliers(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    product_id: Optional[int] = Query(None, description="Filter by product ID"),
    supplier_id: Optional[int] = Query(None, description="Filter by supplier ID"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get list of product suppliers from the user's company"""
    pagination = PaginationParams(page=page, size=size)
    
    product_supplier_service = ProductSupplierService(db)
    product_suppliers, total = await product_supplier_service.get_product_suppliers(
        company_id,
        product_id=product_id,
        supplier_id=supplier_id,
        pagination=pagination
    )
    
    pages = (total + size - 1) // size
    
    # Convert to response format
    product_supplier_responses = []
    for ps in product_suppliers:
        data = {
            "id": ps.id,
            "product_id": ps.product_id,
            "supplier_id": ps.supplier_id,
            "purchase_price": ps.purchase_price,
            "is_primary": ps.is_primary,
            "created_at": ps.created_at,
            "updated_at": ps.updated_at,
            "supplier": {
                "id": ps.supplier.id,
                "identification": ps.supplier.identification,
                "full_name": ps.supplier.full_name,
                "business_name": ps.supplier.business_name,
                "is_active": ps.supplier.is_active
            } if ps.supplier else None
        }
        product_supplier_responses.append(ProductSupplierResponse.model_validate(data))
    
    return ListResponse(
        data=product_supplier_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Product suppliers list retrieved"
    )


@router.get("/product/{product_id}", response_model=ListResponse[ProductSupplierResponse])
async def get_product_suppliers_by_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get all suppliers for a specific product"""
    product_supplier_service = ProductSupplierService(db)
    product_suppliers = await product_supplier_service.get_product_suppliers_by_product(
        product_id,
        company_id
    )
    
    # Convert to response format
    product_supplier_responses = []
    for ps in product_suppliers:
        data = {
            "id": ps.id,
            "product_id": ps.product_id,
            "supplier_id": ps.supplier_id,
            "purchase_price": ps.purchase_price,
            "is_primary": ps.is_primary,
            "created_at": ps.created_at,
            "updated_at": ps.updated_at,
            "supplier": {
                "id": ps.supplier.id,
                "identification": ps.supplier.identification,
                "full_name": ps.supplier.full_name,
                "business_name": ps.supplier.business_name,
                "is_active": ps.supplier.is_active
            } if ps.supplier else None
        }
        product_supplier_responses.append(ProductSupplierResponse.model_validate(data))
    
    return ListResponse(
        data=product_supplier_responses,
        total=len(product_supplier_responses),
        page=1,
        size=len(product_supplier_responses),
        pages=1,
        message="Product suppliers retrieved"
    )


@router.get("/{product_supplier_id}", response_model=DataResponse[ProductSupplierResponse])
async def get_product_supplier(
    product_supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Get product supplier by ID from the user's company"""
    product_supplier_service = ProductSupplierService(db)
    product_supplier = await product_supplier_service.get_product_supplier_by_id(
        product_supplier_id,
        company_id
    )
    
    if not product_supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product supplier relationship not found"
        )
    
    data = {
        "id": product_supplier.id,
        "product_id": product_supplier.product_id,
        "supplier_id": product_supplier.supplier_id,
        "purchase_price": product_supplier.purchase_price,
        "is_primary": product_supplier.is_primary,
        "created_at": product_supplier.created_at,
        "updated_at": product_supplier.updated_at,
        "supplier": {
            "id": product_supplier.supplier.id,
            "identification": product_supplier.supplier.identification,
            "full_name": product_supplier.supplier.full_name,
            "business_name": product_supplier.supplier.business_name,
            "is_active": product_supplier.supplier.is_active
        } if product_supplier.supplier else None
    }
    
    return DataResponse(
        data=ProductSupplierResponse.model_validate(data),
        message="Product supplier retrieved"
    )


@router.post("/", response_model=DataResponse[ProductSupplierResponse])
async def create_product_supplier(
    product_supplier_data: ProductSupplierCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Create new product supplier relationship"""
    try:
        product_supplier_service = ProductSupplierService(db)
        product_supplier = await product_supplier_service.create_product_supplier(
            product_supplier_data,
            company_id
        )
        
        data = {
            "id": product_supplier.id,
            "product_id": product_supplier.product_id,
            "supplier_id": product_supplier.supplier_id,
            "purchase_price": product_supplier.purchase_price,
            "is_primary": product_supplier.is_primary,
            "created_at": product_supplier.created_at,
            "updated_at": product_supplier.updated_at,
            "supplier": {
                "id": product_supplier.supplier.id,
                "identification": product_supplier.supplier.identification,
                "full_name": product_supplier.supplier.full_name,
                "business_name": product_supplier.supplier.business_name,
                "is_active": product_supplier.supplier.is_active
            } if product_supplier.supplier else None
        }
        
        return DataResponse(
            data=ProductSupplierResponse.model_validate(data),
            message="Product supplier relationship created successfully"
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
    except Exception as e:
        print(f"Error creating product supplier: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while creating product supplier"
        )


@router.put("/{product_supplier_id}", response_model=DataResponse[ProductSupplierResponse])
async def update_product_supplier(
    product_supplier_id: int,
    product_supplier_data: ProductSupplierUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Update product supplier relationship from the user's company"""
    try:
        product_supplier_service = ProductSupplierService(db)
        product_supplier = await product_supplier_service.update_product_supplier(
            product_supplier_id,
            product_supplier_data,
            company_id
        )
        
        data = {
            "id": product_supplier.id,
            "product_id": product_supplier.product_id,
            "supplier_id": product_supplier.supplier_id,
            "purchase_price": product_supplier.purchase_price,
            "is_primary": product_supplier.is_primary,
            "created_at": product_supplier.created_at,
            "updated_at": product_supplier.updated_at,
            "supplier": {
                "id": product_supplier.supplier.id,
                "identification": product_supplier.supplier.identification,
                "full_name": product_supplier.supplier.full_name,
                "business_name": product_supplier.supplier.business_name,
                "is_active": product_supplier.supplier.is_active
            } if product_supplier.supplier else None
        }
        
        return DataResponse(
            data=ProductSupplierResponse.model_validate(data),
            message="Product supplier relationship updated successfully"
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
    except Exception as e:
        print(f"Error updating product supplier: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while updating product supplier"
        )


@router.delete("/{product_supplier_id}")
async def delete_product_supplier(
    product_supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Delete product supplier relationship permanently from the user's company"""
    try:
        product_supplier_service = ProductSupplierService(db)
        await product_supplier_service.delete_product_supplier(
            product_supplier_id,
            company_id
        )
        
        return DataResponse(
            data=None,
            message="Product supplier relationship deleted successfully"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        print(f"Error deleting product supplier: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error while deleting product supplier"
        )
