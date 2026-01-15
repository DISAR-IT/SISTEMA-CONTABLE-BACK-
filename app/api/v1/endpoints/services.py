from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_vendedor, get_db, get_company_context, get_establishment_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceResponse, ServiceSearch
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.service_service import ServiceService

router = APIRouter()


@router.get("/", response_model=ListResponse[ServiceResponse])
async def get_services(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(5000, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    category: Optional[str] = Query(None, description="Categoría del servicio"),
    is_active: Optional[bool] = Query(None, description="Si está activo"),
    apply_iva: Optional[bool] = Query(None, description="Si aplica IVA"),
    apply_ice: Optional[bool] = Query(None, description="Si aplica ICE"),
    apply_irbpnr: Optional[bool] = Query(None, description="Si aplica IRBPNR"),
    tax_type: Optional[str] = Query(None, description="Tipo de impuesto"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de servicios de la empresa del usuario"""
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = ServiceSearch(
        search=search,
        category=category,
        is_active=is_active,
        apply_iva=apply_iva,
        apply_ice=apply_ice,
        apply_irbpnr=apply_irbpnr,
        tax_type=tax_type
    )
    
    service_service = ServiceService(db)
    services, total = await service_service.get_services(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + size - 1) // size
    
    # Convertir servicios a respuesta incluyendo precios
    service_responses = []
    for service in services:
        service_dict = {
            "id": service.id,
            "company_id": service.company_id,
            "code": service.code,
            "name": service.name,
            "description": service.description,
            "category": service.category,
            "unit_price": service.unit_price,
            "price_external": service.price_external,
            "currency": service.currency,
            "apply_iva": service.apply_iva,
            "apply_ice": service.apply_ice,
            "description_ice": service.description_ice,
            "apply_irbpnr": service.apply_irbpnr,
            "tax_type": service.tax_type,
            "ice_item_id": service.ice_item_id,
            "peso": service.peso,
            "is_active": service.is_active,
            "created_at": service.created_at,
            "updated_at": service.updated_at,
        }
        if hasattr(service, 'prices') and service.prices:
            from app.schemas.price_type import ServicePriceResponse
            service_dict["prices"] = [ServicePriceResponse.model_validate({
                "id": p.id,
                "service_id": p.service_id,
                "price_type_id": p.price_type_id,
                "price": p.price,
                "currency": p.currency,
                "created_at": p.created_at,
                "updated_at": p.updated_at,
                "price_type": {
                    "id": p.price_type.id,
                    "company_id": p.price_type.company_id,
                    "name": p.price_type.name,
                    "description": p.price_type.description,
                    "is_active": p.price_type.is_active,
                    "created_at": p.price_type.created_at,
                    "updated_at": p.price_type.updated_at
                } if p.price_type else None
            }) for p in service.prices]
        service_responses.append(ServiceResponse.model_validate(service_dict))
    
    return ListResponse(
        data=service_responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de servicios obtenida"
    )


@router.get("/{service_id}", response_model=DataResponse[ServiceResponse])
async def get_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener servicio por ID de la empresa del usuario"""
    service_service = ServiceService(db)
    service = await service_service.get_service_by_id(service_id, company_id)
    
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado"
        )
    
    # Incluir precios si existen
    service_dict = {
        "id": service.id,
        "company_id": service.company_id,
        "code": service.code,
        "name": service.name,
        "description": service.description,
        "category": service.category,
        "unit_price": service.unit_price,
        "price_external": service.price_external,
        "currency": service.currency,
        "apply_iva": service.apply_iva,
        "apply_ice": service.apply_ice,
        "description_ice": service.description_ice,
        "apply_irbpnr": service.apply_irbpnr,
        "tax_type": service.tax_type,
        "ice_item_id": service.ice_item_id,
        "peso": service.peso,
        "is_active": service.is_active,
        "created_at": service.created_at,
        "updated_at": service.updated_at,
    }
    if hasattr(service, 'prices') and service.prices:
        from app.schemas.price_type import ServicePriceResponse
        service_dict["prices"] = [ServicePriceResponse.model_validate({
            "id": p.id,
            "service_id": p.service_id,
            "price_type_id": p.price_type_id,
            "price": p.price,
            "currency": p.currency,
            "created_at": p.created_at,
            "updated_at": p.updated_at,
            "price_type": {
                "id": p.price_type.id,
                "company_id": p.price_type.company_id,
                "name": p.price_type.name,
                "description": p.price_type.description,
                "is_active": p.price_type.is_active,
                "created_at": p.price_type.created_at,
                "updated_at": p.price_type.updated_at
            } if p.price_type else None
        }) for p in service.prices]
    
    return DataResponse(
        data=ServiceResponse.model_validate(service_dict),
        message="Servicio obtenido"
    )


@router.post("/", response_model=DataResponse[ServiceResponse])
async def create_service(
    service_data: ServiceCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Crear nuevo servicio en la empresa del usuario"""
    try:
        service_service = ServiceService(db)
        service = await service_service.create_service(service_data, company_id, emission_point_id)
        
        return DataResponse(
            data=ServiceResponse.model_validate(service),
            message="Servicio creado exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        # Log del error para debugging
        print(f"Error al crear servicio: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al crear el servicio"
        )


@router.put("/{service_id}", response_model=DataResponse[ServiceResponse])
async def update_service(
    service_id: int,
    service_data: ServiceUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar servicio de la empresa del usuario"""
    try:
        service_service = ServiceService(db)
        service = await service_service.update_service(service_id, service_data, company_id)
        
        return DataResponse(
            data=ServiceResponse.model_validate(service),
            message="Servicio actualizado exitosamente"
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


@router.delete("/{service_id}")
async def delete_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar servicio permanentemente de la empresa del usuario"""
    try:
        service_service = ServiceService(db)
        await service_service.delete_service(service_id, company_id)
        
        return DataResponse(
            data=None,
            message="Servicio eliminado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{service_id}/deactivate", response_model=DataResponse[ServiceResponse])
async def deactivate_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Desactivar servicio de la empresa del usuario"""
    try:
        service_service = ServiceService(db)
        service = await service_service.deactivate_service(service_id, company_id)
        
        return DataResponse(
            data=ServiceResponse.model_validate(service),
            message="Servicio desactivado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.patch("/{service_id}/activate", response_model=DataResponse[ServiceResponse])
async def activate_service(
    service_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Activar servicio de la empresa del usuario"""
    try:
        service_service = ServiceService(db)
        service = await service_service.activate_service(service_id, company_id)
        
        return DataResponse(
            data=ServiceResponse.model_validate(service),
            message="Servicio activado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
