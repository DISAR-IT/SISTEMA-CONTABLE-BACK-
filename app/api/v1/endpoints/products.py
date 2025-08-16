from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db
from app.core.database import get_db
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse, ProductSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=ListResponse[ProductResponse])
async def get_products(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Obtener lista de productos"""
    # TODO: Implementar servicio de productos
    return ListResponse(
        data=[],
        total=0,
        page=page,
        size=size,
        pages=0,
        message="Lista de productos obtenida"
    )


@router.get("/{product_id}", response_model=DataResponse[ProductResponse])
async def get_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Obtener producto por ID"""
    # TODO: Implementar servicio de productos
    return DataResponse(
        data=None,
        message="Producto obtenido"
    )


@router.post("/", response_model=DataResponse[ProductResponse])
async def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Crear nuevo producto"""
    # TODO: Implementar servicio de productos
    return DataResponse(
        data=None,
        message="Producto creado exitosamente"
    )


@router.put("/{product_id}", response_model=DataResponse[ProductResponse])
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Actualizar producto"""
    # TODO: Implementar servicio de productos
    return DataResponse(
        data=None,
        message="Producto actualizado exitosamente"
    )


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Eliminar producto"""
    # TODO: Implementar servicio de productos
    return DataResponse(
        data=None,
        message="Producto eliminado exitosamente"
    )


@router.get("/categories/", response_model=ListResponse)
async def get_product_categories(
    current_user: User = Depends(require_admin_or_vendedor)
):
    """Obtener categorías de productos"""
    # TODO: Implementar servicio de categorías
    return ListResponse(
        data=[],
        total=0,
        page=1,
        size=10,
        pages=0,
        message="Categorías de productos obtenidas"
    )
