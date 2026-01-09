from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_vendedor, get_db, get_company_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.price_type import PriceTypeCreate, PriceTypeUpdate, PriceTypeResponse, ProductPriceCreate, ProductPriceUpdate, ServicePriceCreate, ServicePriceUpdate
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.price_type_service import PriceTypeService

router = APIRouter()


@router.get("/", response_model=ListResponse[PriceTypeResponse])
async def get_price_types(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    is_active: Optional[bool] = Query(None, description="Si está activo"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de tipos de precios de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    price_type_service = PriceTypeService(db)
    price_types, total = await price_type_service.get_price_types(company_id, pagination, is_active, emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[PriceTypeResponse.model_validate(pt) for pt in price_types],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de tipos de precios obtenida"
    )


@router.get("/{price_type_id}", response_model=DataResponse[PriceTypeResponse])
async def get_price_type(
    price_type_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener tipo de precio por ID de la empresa del usuario"""
    price_type_service = PriceTypeService(db)
    price_type = await price_type_service.get_price_type_by_id(price_type_id, company_id)
    
    if not price_type:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tipo de precio no encontrado"
        )
    
    return DataResponse(
        data=PriceTypeResponse.model_validate(price_type),
        message="Tipo de precio obtenido"
    )


@router.post("/", response_model=DataResponse[PriceTypeResponse])
async def create_price_type(
    price_type_data: PriceTypeCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo tipo de precio en la empresa del usuario"""
    try:
        price_type_service = PriceTypeService(db)
        price_type = await price_type_service.create_price_type(price_type_data, company_id, emission_point_id)
        
        return DataResponse(
            data=PriceTypeResponse.model_validate(price_type),
            message="Tipo de precio creado exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.put("/{price_type_id}", response_model=DataResponse[PriceTypeResponse])
async def update_price_type(
    price_type_id: int,
    price_type_data: PriceTypeUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar tipo de precio de la empresa del usuario"""
    try:
        price_type_service = PriceTypeService(db)
        price_type = await price_type_service.update_price_type(price_type_id, price_type_data, company_id)
        
        return DataResponse(
            data=PriceTypeResponse.model_validate(price_type),
            message="Tipo de precio actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.delete("/{price_type_id}")
async def delete_price_type(
    price_type_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar tipo de precio permanentemente de la empresa del usuario"""
    try:
        price_type_service = PriceTypeService(db)
        await price_type_service.delete_price_type(price_type_id, company_id)
        
        return DataResponse(
            data=None,
            message="Tipo de precio eliminado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{price_type_id}/activate", response_model=DataResponse[PriceTypeResponse])
async def activate_price_type(
    price_type_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar tipo de precio"""
    try:
        price_type_service = PriceTypeService(db)
        price_type = await price_type_service.activate_price_type(price_type_id, company_id)
        
        return DataResponse(
            data=PriceTypeResponse.model_validate(price_type),
            message="Tipo de precio activado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{price_type_id}/deactivate", response_model=DataResponse[PriceTypeResponse])
async def deactivate_price_type(
    price_type_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar tipo de precio"""
    try:
        price_type_service = PriceTypeService(db)
        price_type = await price_type_service.deactivate_price_type(price_type_id, company_id)
        
        return DataResponse(
            data=PriceTypeResponse.model_validate(price_type),
            message="Tipo de precio desactivado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post("/products/{product_id}/prices", response_model=DataResponse)
async def create_product_price(
    product_id: int,
    price_data: ProductPriceCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear precio de producto"""
    try:
        price_type_service = PriceTypeService(db)
        product_price = await price_type_service.create_product_price(product_id, price_data, company_id)
        
        from app.schemas.price_type import ProductPriceResponse
        return DataResponse(
            data=ProductPriceResponse.model_validate(product_price),
            message="Precio de producto creado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.put("/products/{product_id}/prices/{price_id}", response_model=DataResponse)
async def update_product_price(
    product_id: int,
    price_id: int,
    price_data: ProductPriceUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar precio de producto"""
    try:
        price_type_service = PriceTypeService(db)
        product_price = await price_type_service.update_product_price(
            price_id, price_data.model_dump(exclude_unset=True), company_id
        )
        
        from app.schemas.price_type import ProductPriceResponse
        return DataResponse(
            data=ProductPriceResponse.model_validate(product_price),
            message="Precio de producto actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post("/services/{service_id}/prices", response_model=DataResponse)
async def create_service_price(
    service_id: int,
    price_data: ServicePriceCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear precio de servicio"""
    try:
        price_type_service = PriceTypeService(db)
        service_price = await price_type_service.create_service_price(service_id, price_data, company_id)
        
        from app.schemas.price_type import ServicePriceResponse
        return DataResponse(
            data=ServicePriceResponse.model_validate(service_price),
            message="Precio de servicio creado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.put("/services/{service_id}/prices/{price_id}", response_model=DataResponse)
async def update_service_price(
    service_id: int,
    price_id: int,
    price_data: ServicePriceUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar precio de servicio"""
    try:
        price_type_service = PriceTypeService(db)
        service_price = await price_type_service.update_service_price(
            price_id, price_data.model_dump(exclude_unset=True), company_id
        )
        
        from app.schemas.price_type import ServicePriceResponse
        return DataResponse(
            data=ServicePriceResponse.model_validate(service_price),
            message="Precio de servicio actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

