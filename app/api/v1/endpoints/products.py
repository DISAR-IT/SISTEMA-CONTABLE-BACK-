from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.product import ProductCreate, ProductUpdate, ProductResponse, ProductSearch, StockMovementCreate, StockMovementResponse, StockAdjustmentRequest
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.product_service import ProductService
from app.models.product import StockMovementType

router = APIRouter()


def product_to_dict(product):
    """Convertir producto a diccionario para la respuesta"""
    return {
        "id": product.id,
        "code": product.code,
        "barcode": product.barcode,
        "name": product.name,
        "description": product.description,
        "category_id": product.category_id,
        "unit_price": product.unit_price,
        "cost_price": product.cost_price,
        "currency": product.currency,
        "apply_iva": product.apply_iva,
        "apply_ice": product.apply_ice,
        "description_ice": product.description_ice,
        "apply_irbpnr": product.apply_irbpnr,
        "tax_type": product.tax_type,
        "ice_item_id": product.ice_item_id,
        "stock_quantity": product.stock_quantity,
        "min_stock": product.min_stock,
        "max_stock": product.max_stock,
        "unit_measure": product.unit_measure,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
        "category": {
            "id": product.category.id,
            "name": product.category.name,
            "description": product.category.description,
            "is_active": product.category.is_active,
            "created_at": product.category.created_at,
            "updated_at": product.category.updated_at
        } if product.category else None
    }


@router.get("/", response_model=ListResponse[ProductResponse])
async def get_products(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de productos de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ProductSearch(search=search) if search else None
    
    product_service = ProductService(db)
    products, total = await product_service.get_products(company_id, pagination, search_params)
    
    pages = (total + size - 1) // size
    
    # Convertir productos a respuesta usando la función helper
    product_responses = [ProductResponse.model_validate(product_to_dict(product)) for product in products]
    
    return ListResponse(
        data=product_responses,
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
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener producto por ID de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.get_product_by_id(product_id, company_id)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado"
        )
    
    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto obtenido"
    )


@router.post("/", response_model=DataResponse[ProductResponse])
async def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo producto en la empresa del usuario"""
    try:
        product_service = ProductService(db)
        product = await product_service.create_product(product_data, company_id)
        
        return DataResponse(
            data=ProductResponse.model_validate(product_to_dict(product)),
            message="Producto creado exitosamente"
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
        # Log del error para debugging
        print(f"Error al crear producto: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al crear el producto"
        )


@router.put("/{product_id}", response_model=DataResponse[ProductResponse])
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.update_product(product_id, product_data, company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto actualizado exitosamente"
    )


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar producto permanentemente de la empresa del usuario"""
    product_service = ProductService(db)
    await product_service.delete_product(product_id, company_id)
    
    return DataResponse(
        data=None,
        message="Producto eliminado exitosamente"
    )


@router.patch("/{product_id}/deactivate", response_model=DataResponse[ProductResponse])
async def deactivate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.deactivate_product(product_id, company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto desactivado exitosamente"
    )


@router.patch("/{product_id}/activate", response_model=DataResponse[ProductResponse])
async def activate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.activate_product(product_id, company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto activado exitosamente"
    )


from pydantic import BaseModel

class StockUpdateRequest(BaseModel):
    quantity: int = Field(..., description="Cantidad a agregar o restar del stock")

@router.patch("/{product_id}/stock", response_model=DataResponse[ProductResponse])
async def update_product_stock(
    product_id: int,
    stock_data: StockUpdateRequest,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar stock de producto"""
    product_service = ProductService(db)
    product = await product_service.update_stock(product_id, stock_data.quantity, company_id)
    
    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Stock actualizado exitosamente"
    )


@router.post("/{product_id}/stock-movements", response_model=DataResponse[ProductResponse])
async def create_stock_movement(
    product_id: int,
    body: StockMovementCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear movimiento de stock (INPUT/OUTPUT) y ajustar inventario automáticamente."""
    if body.product_id and body.product_id != product_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="product_id del body no coincide con la ruta")
    try:
        service = ProductService(db)
        product = await service.create_stock_movement(
            company_id=company_id,
            product_id=product_id,
            movement_type=StockMovementType(body.type),
            quantity=body.quantity,
            reference=body.reference,
            note=body.note,
        )
        return DataResponse(data=ProductResponse.model_validate(product_to_dict(product)), message="Movimiento de stock creado y aplicado")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{product_id}/stock-movements", response_model=ListResponse[StockMovementResponse])
async def list_stock_movements(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Listar movimientos de stock de un producto."""
    service = ProductService(db)
    movements = await service.list_stock_movements(company_id, product_id)
    items = [
        StockMovementResponse.model_validate({
            "id": m.id,
            "product_id": m.product_id,
            "type": m.type.value if m.type is not None else None,
            "quantity": m.quantity,
            "reference": m.reference,
            "note": m.note,
            "created_at": m.created_at,
            "updated_at": None,
        }) for m in movements
    ]
    return ListResponse(data=items, total=len(items), page=1, size=len(items) or 1, pages=1, message="Movimientos de stock")


@router.post("/{product_id}/stock-adjustment", response_model=DataResponse[ProductResponse])
async def adjust_product_stock(
    product_id: int,
    body: StockAdjustmentRequest,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Aplicar un ajuste de inventario (type=ADJUSTMENT) estableciendo el stock a `new_stock`.
    Casos de uso: diferencia física, error humano, auditoría (pérdidas/sobrantes).
    """
    try:
        service = ProductService(db)
        product = await service.adjust_stock(
            company_id=company_id,
            product_id=product_id,
            new_stock=body.new_stock,
            reason=body.reason,
        )
        return DataResponse(
            data=ProductResponse.model_validate(product_to_dict(product)),
            message="Ajuste de inventario aplicado correctamente"
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("/categories/", response_model=ListResponse)
async def get_product_categories(
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Obtener categorías de productos de la empresa del usuario"""
    from app.models.product import ProductCategory
    
    result = await db.execute(
        select(ProductCategory).where(ProductCategory.company_id == current_user.company_id)
    )
    categories = result.scalars().all()
    
    category_data = [
        {
            "id": cat.id,
            "name": cat.name,
            "description": cat.description,
            "is_active": cat.is_active,
            "created_at": cat.created_at,
            "updated_at": cat.updated_at
        }
        for cat in categories
    ]
    
    return ListResponse(
        data=category_data,
        total=len(category_data),
        page=1,
        size=len(category_data),
        pages=1,
        message="Categorías de productos obtenidas"
    )


@router.post("/categories/", response_model=DataResponse)
async def create_product_category(
    category_data: dict,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db)
):
    """Crear nueva categoría de productos"""
    from app.models.product import ProductCategory
    
    category = ProductCategory(
        company_id=current_user.company_id,
        name=category_data.get("name", "Nueva Categoría"),
        description=category_data.get("description"),
        is_active=True
    )
    
    db.add(category)
    await db.commit()
    await db.refresh(category)
    
    return DataResponse(
        data={
            "id": category.id,
            "name": category.name,
            "description": category.description,
            "is_active": category.is_active,
            "created_at": category.created_at,
            "updated_at": category.updated_at
        },
        message="Categoría creada exitosamente"
    )
