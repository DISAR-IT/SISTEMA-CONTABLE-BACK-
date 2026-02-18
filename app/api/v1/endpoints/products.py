from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from app.api.deps import (
    get_current_active_user,
    require_admin_or_vendedor,
    get_db,
    get_company_context,
    get_current_active_seller,
    get_optional_establishment_context,
    get_establishment_context,
)
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductSearch,
    ProductCategoryUpdate,
    ProductCategoryResponse,
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.models.seller import Seller
from app.services.product_service import ProductService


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
        "currency": product.currency,
        "apply_iva": product.apply_iva,
        "apply_ice": product.apply_ice,
        "description_ice": product.description_ice,
        "apply_irbpnr": product.apply_irbpnr,
        "tax_type": product.tax_type,
        "ice_item_id": product.ice_item_id,
        # Evitar que datos legacy/incorrectos tumben el endpoint:
        # ProductResponse valida stock_quantity >= 0
        "stock_quantity": max(int(product.stock_quantity or 0), 0),
        "min_stock": product.min_stock,
        "max_stock": product.max_stock,
        "unit_measure": product.unit_measure,
        "peso": product.peso,
        "is_active": product.is_active,
        "created_at": product.created_at,
        "updated_at": product.updated_at,
        "category": (
            {
                "id": product.category.id,
                "name": product.category.name,
                "description": product.category.description,
                "is_active": product.category.is_active,
                "created_at": product.category.created_at,
                "updated_at": product.category.updated_at,
            }
            if product.category
            else None
        ),
    }


@router.get("/", response_model=ListResponse[ProductResponse])
async def get_products(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """Obtener lista de productos de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ProductSearch(search=search) if search else None

    product_service = ProductService(db)
    products, total = await product_service.get_products(
        company_id, pagination, search_params, point_emission_id
    )

    # Calcular total_stock por lote para evitar N+1
    from app.models.product_stock import ProductStock

    ids = [p.id for p in products]
    totals_map = {}
    if ids:
        rows = await db.execute(
            select(
                ProductStock.product_id,
                func.coalesce(func.sum(ProductStock.quantity), 0),
            )
            .where(ProductStock.product_id.in_(ids))
            .group_by(ProductStock.product_id)
        )
        totals_map = {pid: qty for pid, qty in rows.all()}

    pages = (total + size - 1) // size

    # Convertir productos a respuesta usando la función helper
    product_responses = []
    for product in products:
        data = product_to_dict(product)
        data["total_stock"] = totals_map.get(product.id, 0)
        # Incluir precios si existen
        if hasattr(product, "prices") and product.prices:
            from app.schemas.price_type import ProductPriceResponse

            data["prices"] = [
                ProductPriceResponse.model_validate(
                    {
                        "id": p.id,
                        "product_id": p.product_id,
                        "price_type_id": p.price_type_id,
                        "price": p.price,
                        "currency": p.currency,
                        "created_at": p.created_at,
                        "updated_at": p.updated_at,
                        "price_type": (
                            {
                                "id": p.price_type.id,
                                "company_id": p.price_type.company_id,
                                "name": p.price_type.name,
                                "description": p.price_type.description,
                                "is_active": p.price_type.is_active,
                                "created_at": p.price_type.created_at,
                                "updated_at": p.price_type.updated_at,
                            }
                            if p.price_type
                            else None
                        ),
                    }
                )
                for p in product.prices
            ]
        product_responses.append(ProductResponse.model_validate(data))

    return ListResponse(
        data=product_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de productos obtenida",
    )


@router.get("/{product_id}", response_model=DataResponse[ProductResponse])
async def get_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Obtener producto por ID de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.get_product_by_id(product_id, company_id)

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado"
        )

    # total_stock del producto
    from app.models.product_stock import ProductStock

    row = await db.execute(
        select(func.coalesce(func.sum(ProductStock.quantity), 0)).where(
            ProductStock.product_id == product.id
        )
    )
    total_stock = row.scalar() or 0
    data = product_to_dict(product)
    data["total_stock"] = total_stock
    # Incluir precios si existen
    if hasattr(product, "prices") and product.prices:
        from app.schemas.price_type import ProductPriceResponse

        data["prices"] = [
            ProductPriceResponse.model_validate(
                {
                    "id": p.id,
                    "product_id": p.product_id,
                    "price_type_id": p.price_type_id,
                    "price": p.price,
                    "currency": p.currency,
                    "created_at": p.created_at,
                    "updated_at": p.updated_at,
                    "price_type": (
                        {
                            "id": p.price_type.id,
                            "company_id": p.price_type.company_id,
                            "name": p.price_type.name,
                            "description": p.price_type.description,
                            "is_active": p.price_type.is_active,
                            "created_at": p.price_type.created_at,
                            "updated_at": p.price_type.updated_at,
                        }
                        if p.price_type
                        else None
                    ),
                }
            )
            for p in product.prices
        ]
    return DataResponse(
        data=ProductResponse.model_validate(data), message="Producto obtenido"
    )


@router.get("/code/{product_code}", response_model=DataResponse[ProductResponse])
async def get_product_by_code_endpoint(
    product_code: str,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Obtener producto por código de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.get_product_by_code(product_code, company_id)

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Producto con código {product_code} no encontrado",
        )

    # total_stock del producto
    from app.models.product_stock import ProductStock

    row = await db.execute(
        select(func.coalesce(func.sum(ProductStock.quantity), 0)).where(
            ProductStock.product_id == product.id
        )
    )
    total_stock = row.scalar() or 0
    data = product_to_dict(product)
    data["total_stock"] = total_stock
    # Incluir precios si existen
    if hasattr(product, "prices") and product.prices:
        from app.schemas.price_type import ProductPriceResponse

        data["prices"] = [
            ProductPriceResponse.model_validate(
                {
                    "id": p.id,
                    "product_id": p.product_id,
                    "price_type_id": p.price_type_id,
                    "price": p.price,
                    "currency": p.currency,
                    "created_at": p.created_at,
                    "updated_at": p.updated_at,
                    "price_type": (
                        {
                            "id": p.price_type.id,
                            "company_id": p.price_type.company_id,
                            "name": p.price_type.name,
                            "description": p.price_type.description,
                            "is_active": p.price_type.is_active,
                            "created_at": p.price_type.created_at,
                            "updated_at": p.price_type.updated_at,
                        }
                        if p.price_type
                        else None
                    ),
                }
            )
            for p in product.prices
        ]
    return DataResponse(
        data=ProductResponse.model_validate(data),
        message="Producto obtenido por código",
    )


@router.post("/", response_model=DataResponse[ProductResponse])
async def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """Crear nuevo producto en la empresa del usuario"""
    try:
        product_service = ProductService(db)
        product = await product_service.create_product(
            product_data, company_id, emission_point_id
        )

        return DataResponse(
            data=ProductResponse.model_validate(product_to_dict(product)),
            message="Producto creado exitosamente",
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        # Log del error para debugging
        print(f"Error al crear producto: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al crear el producto",
        )


@router.put("/{product_id}", response_model=DataResponse[ProductResponse])
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Actualizar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.update_product(product_id, product_data, company_id)

    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto actualizado exitosamente",
    )


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Eliminar producto permanentemente de la empresa del usuario"""
    product_service = ProductService(db)
    await product_service.delete_product(product_id, company_id)

    return DataResponse(data=None, message="Producto eliminado exitosamente")


@router.patch("/{product_id}/deactivate", response_model=DataResponse[ProductResponse])
async def deactivate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Desactivar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.deactivate_product(product_id, company_id)

    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto desactivado exitosamente",
    )


@router.patch("/{product_id}/activate", response_model=DataResponse[ProductResponse])
async def activate_product(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Activar producto de la empresa del usuario"""
    product_service = ProductService(db)
    product = await product_service.activate_product(product_id, company_id)

    return DataResponse(
        data=ProductResponse.model_validate(product_to_dict(product)),
        message="Producto activado exitosamente",
    )


@router.get("/{product_id}/prices", response_model=ListResponse)
async def get_product_prices(
    product_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Obtener todos los precios de un producto"""
    from app.models.price_type import ProductPrice
    from app.schemas.price_type import ProductPriceResponse

    # Verificar que el producto existe y pertenece a la empresa
    product_service = ProductService(db)
    product = await product_service.get_product_by_id(product_id, company_id)

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado"
        )

    # Obtener todos los precios del producto con sus tipos de precios
    result = await db.execute(
        select(ProductPrice)
        .options(selectinload(ProductPrice.price_type))
        .where(ProductPrice.product_id == product_id)
        .order_by(ProductPrice.price_type_id)
    )
    product_prices = result.scalars().all()

    # Convertir a respuesta
    prices_data = []
    for pp in product_prices:
        price_dict = {
            "id": pp.id,
            "product_id": pp.product_id,
            "price_type_id": pp.price_type_id,
            "price": pp.price,
            "currency": pp.currency,
            "created_at": pp.created_at,
            "updated_at": pp.updated_at,
            "price_type": (
                {
                    "id": pp.price_type.id,
                    "company_id": pp.price_type.company_id,
                    "name": pp.price_type.name,
                    "description": pp.price_type.description,
                    "is_active": pp.price_type.is_active,
                    "created_at": pp.price_type.created_at,
                    "updated_at": pp.price_type.updated_at,
                }
                if pp.price_type
                else None
            ),
        }
        prices_data.append(ProductPriceResponse.model_validate(price_dict))

    return ListResponse(
        data=prices_data,
        total=len(prices_data),
        page=1,
        size=len(prices_data),
        pages=1,
        message=f"Precios del producto {product_id} obtenidos exitosamente",
    )


@router.get("/seller/products", response_model=ListResponse[ProductResponse])
async def get_products_for_seller(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(5000, ge=1, le=5000, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_seller: Seller = Depends(get_current_active_seller),
    db: AsyncSession = Depends(get_db),
):
    """
    Obtener lista de productos de la empresa del vendedor.
    Este endpoint está diseñado para vendedores y usa autenticación por token de vendedor.
    """
    company_id = current_seller.company_id
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ProductSearch(search=search) if search else None

    product_service = ProductService(db)
    products, total = await product_service.get_products(
        company_id, pagination, search_params
    )

    # Calcular total_stock por lote para evitar N+1
    from app.models.product_stock import ProductStock

    ids = [p.id for p in products]
    totals_map = {}
    if ids:
        rows = await db.execute(
            select(
                ProductStock.product_id,
                func.coalesce(func.sum(ProductStock.quantity), 0),
            )
            .where(ProductStock.product_id.in_(ids))
            .group_by(ProductStock.product_id)
        )
        totals_map = {pid: qty for pid, qty in rows.all()}

    pages = (total + size - 1) // size

    # Convertir productos a respuesta usando la función helper
    product_responses = []
    for product in products:
        data = product_to_dict(product)
        data["total_stock"] = totals_map.get(product.id, 0)
        # Incluir precios si existen
        if hasattr(product, "prices") and product.prices:
            from app.schemas.price_type import ProductPriceResponse

            data["prices"] = [
                ProductPriceResponse.model_validate(
                    {
                        "id": p.id,
                        "product_id": p.product_id,
                        "price_type_id": p.price_type_id,
                        "price": p.price,
                        "currency": p.currency,
                        "created_at": p.created_at,
                        "updated_at": p.updated_at,
                        "price_type": (
                            {
                                "id": p.price_type.id,
                                "company_id": p.price_type.company_id,
                                "name": p.price_type.name,
                                "description": p.price_type.description,
                                "is_active": p.price_type.is_active,
                                "created_at": p.price_type.created_at,
                                "updated_at": p.price_type.updated_at,
                            }
                            if p.price_type
                            else None
                        ),
                    }
                )
                for p in product.prices
            ]
        product_responses.append(ProductResponse.model_validate(data))

    return ListResponse(
        data=product_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de productos obtenida",
    )


@router.get("/categories/", response_model=ListResponse)
async def get_product_categories(
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    """Obtener categorías de productos de la empresa del usuario"""
    from app.models.product import ProductCategory

    result = await db.execute(
        select(ProductCategory)
        .options(
            selectinload(ProductCategory.purchase_iva_account),
            selectinload(ProductCategory.purchase_iva_0_account),
            selectinload(ProductCategory.sale_iva_account),
            selectinload(ProductCategory.sale_iva_0_account),
            selectinload(ProductCategory.cost_account),
        )
        .where(ProductCategory.company_id == current_user.company_id)
    )
    categories = result.scalars().all()

    def account_info(account):
        if not account:
            return {"code": None, "name": None}
        return {"code": account.code, "name": account.name}

    category_data = [
        {
            "id": cat.id,
            "name": cat.name,
            "description": cat.description,
            "is_active": cat.is_active,
            "purchase_iva_account_id": cat.purchase_iva_account_id,
            "purchase_iva_account_code": account_info(cat.purchase_iva_account)["code"],
            "purchase_iva_account_name": account_info(cat.purchase_iva_account)["name"],
            "purchase_iva_0_account_id": cat.purchase_iva_0_account_id,
            "purchase_iva_0_account_code": account_info(cat.purchase_iva_0_account)[
                "code"
            ],
            "purchase_iva_0_account_name": account_info(cat.purchase_iva_0_account)[
                "name"
            ],
            "sale_iva_account_id": cat.sale_iva_account_id,
            "sale_iva_account_code": account_info(cat.sale_iva_account)["code"],
            "sale_iva_account_name": account_info(cat.sale_iva_account)["name"],
            "sale_iva_0_account_id": cat.sale_iva_0_account_id,
            "sale_iva_0_account_code": account_info(cat.sale_iva_0_account)["code"],
            "sale_iva_0_account_name": account_info(cat.sale_iva_0_account)["name"],
            "cost_account_id": cat.cost_account_id,
            "cost_account_code": account_info(cat.cost_account)["code"],
            "cost_account_name": account_info(cat.cost_account)["name"],
            "created_at": cat.created_at,
            "updated_at": cat.updated_at,
        }
        for cat in categories
    ]

    return ListResponse(
        data=category_data,
        total=len(category_data),
        page=1,
        size=len(category_data),
        pages=1,
        message="Categorías de productos obtenidas",
    )


@router.post("/categories/", response_model=DataResponse)
async def create_product_category(
    category_data: dict,
    current_user: User = Depends(require_admin_or_vendedor),
    db: AsyncSession = Depends(get_db),
):
    """Crear nueva categoría de productos"""
    from app.models.product import ProductCategory

    category = ProductCategory(
        company_id=current_user.company_id,
        name=category_data.get("name", "Nueva Categoría"),
        description=category_data.get("description"),
        is_active=True,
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
            "updated_at": category.updated_at,
        },
        message="Categoría creada exitosamente",
    )


@router.put("/categories/{category_id}", response_model=DataResponse)
async def update_product_category(
    category_id: int,
    category_data: ProductCategoryUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Actualizar categoría de producto"""
    product_service = ProductService(db)
    category = await product_service.update_product_category(
        category_id, category_data, company_id
    )

    return DataResponse(
        data={
            "id": category.id,
            "name": category.name,
            "description": category.description,
            "is_active": category.is_active,
            "created_at": category.created_at,
            "updated_at": category.updated_at,
        },
        message="Categoría actualizada exitosamente",
    )


@router.delete("/categories/{category_id}", response_model=DataResponse[bool])
async def delete_product_category(
    category_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Eliminar categoría de producto"""
    product_service = ProductService(db)
    await product_service.delete_product_category(category_id, company_id)

    return DataResponse(data=True, message="Categoría eliminada exitosamente")
