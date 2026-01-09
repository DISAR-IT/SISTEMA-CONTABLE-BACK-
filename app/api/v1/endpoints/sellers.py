from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, get_establishment_context, get_optional_establishment_context, require_roles_or_permission
from app.schemas.seller import SellerCreate, SellerUpdate, SellerResponse, SellerSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User, UserRole
from app.services.seller_service import SellerService

router = APIRouter()


@router.get("/", response_model=ListResponse[SellerResponse])
async def get_sellers(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de vendedores de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = SellerSearch(search=search) if search else None
    
    seller_service = SellerService(db)
    sellers, total = await seller_service.get_sellers(company_id, pagination, search_params, emission_point_id)
    
    pages = (total + size - 1) // size
    
    return ListResponse(
        data=[SellerResponse.model_validate(s) for s in sellers],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de vendedores obtenida"
    )


@router.get("/{seller_id}", response_model=DataResponse[SellerResponse])
async def get_seller(
    seller_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener vendedor por ID de la empresa del usuario"""
    seller_service = SellerService(db)
    seller = await seller_service.get_seller_by_id(seller_id, company_id)
    
    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendedor no encontrado"
        )
    
    return DataResponse(
        data=SellerResponse.model_validate(seller),
        message="Vendedor obtenido"
    )


@router.post("/", response_model=DataResponse[SellerResponse])
async def create_seller(
    seller_data: SellerCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo vendedor en la empresa del usuario"""
    seller_service = SellerService(db)
    seller = await seller_service.create_seller(seller_data, company_id, emission_point_id)
    
    return DataResponse(
        data=SellerResponse.model_validate(seller),
        message="Vendedor creado exitosamente"
    )


@router.put("/{seller_id}", response_model=DataResponse[SellerResponse])
async def update_seller(
    seller_id: int,
    seller_data: SellerUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar vendedor de la empresa del usuario"""
    seller_service = SellerService(db)
    seller = await seller_service.update_seller(seller_id, seller_data, company_id)
    
    return DataResponse(
        data=SellerResponse.model_validate(seller),
        message="Vendedor actualizado exitosamente"
    )


@router.delete("/{seller_id}")
async def delete_seller(
    seller_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar vendedor permanentemente de la empresa del usuario"""
    seller_service = SellerService(db)
    await seller_service.delete_seller(seller_id, company_id)
    
    return DataResponse(
        data=None,
        message="Vendedor eliminado exitosamente"
    )


@router.patch("/{seller_id}/deactivate", response_model=DataResponse[SellerResponse])
async def deactivate_seller(
    seller_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar vendedor de la empresa del usuario"""
    seller_service = SellerService(db)
    seller = await seller_service.deactivate_seller(seller_id, company_id)
    
    return DataResponse(
        data=SellerResponse.model_validate(seller),
        message="Vendedor desactivado exitosamente"
    )


@router.patch("/{seller_id}/activate", response_model=DataResponse[SellerResponse])
async def activate_seller(
    seller_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar vendedor de la empresa del usuario"""
    seller_service = SellerService(db)
    seller = await seller_service.activate_seller(seller_id, company_id)
    
    return DataResponse(
        data=SellerResponse.model_validate(seller),
        message="Vendedor activado exitosamente"
    )






