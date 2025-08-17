from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db
from app.core.database import get_db
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse, ProductSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.product_service import ProductService

router = APIRouter()


@router.get("/", response_model=ListResponse[ProductResponse])
async def get_products(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de productos de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ProductSearch(search=search) if search else None
    
    product_service = ProductService(db)
    products, total = await product_service.get_products(current_user.company_id, pagination, search_params)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[ProductResponse.model_validate(product) for product in products],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de productos obtenida"
    )


@router.get("/{product_id}", response_model=DataResponse[ProductResponse])
async def get_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Obtener producto por ID de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.get_product_by_id(product_id, current_user.company_id)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado"
        )
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Producto obtenido"
    )


@router.post("/", response_model=DataResponse[ProductResponse])
async def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo producto en la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.create_product(product_data, current_user.company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Producto creado exitosamente"
    )


@router.put("/{product_id}", response_model=DataResponse[ProductResponse])
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.update_product(product_id, product_data, current_user.company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Producto actualizado exitosamente"
    )


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar producto permanentemente de la empresa del usuario"""
    product_service = ProductService(db)
    await product_service.delete_product(product_id, current_user.company_id)
    
    return DataResponse(
        data=None,
        message="Producto eliminado exitosamente"
    )


@router.patch("/{product_id}/deactivate", response_model=DataResponse[ProductResponse])
async def deactivate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.deactivate_product(product_id, current_user.company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Producto desactivado exitosamente"
    )


@router.patch("/{product_id}/activate", response_model=DataResponse[ProductResponse])
async def activate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Activar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.activate_product(product_id, current_user.company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Producto activado exitosamente"
    )


@router.patch("/{product_id}/stock", response_model=DataResponse[ProductResponse])
async def update_product_stock(
    product_id: int,
    quantity: int,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar stock de producto"""
    product_service = ProductService(db)
    product = await product_service.update_stock(product_id, quantity, current_user.company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product),
        message="Stock actualizado exitosamente"
    )


@router.get("/categories/", response_model=ListResponse)
async def get_product_categories(
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Obtener categorías de productos de la empresa del usuario"""
    # TODO: Implementar servicio de categorías de productos
    return ListResponse(
        data=[],
        total=0,
        page=1,
        size=10,
        pages=0,
        message="Categorías de productos obtenidas"
    )
