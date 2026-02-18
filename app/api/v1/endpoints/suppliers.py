from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    require_admin_or_vendedor,
    get_db,
    get_company_context,
    get_establishment_context,
    get_optional_establishment_context,
)
from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
    SupplierResponse,
    SupplierSearch,
    SupplierGroupCreate,
    SupplierGroupUpdate,
    SupplierGroupResponse,
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.models.client import ClientType
from app.services.supplier_service import SupplierService, SupplierGroupService

router = APIRouter()


# ===========================================================================
# Supplier Group Endpoints  (must be declared BEFORE /{supplier_id} routes)
# ===========================================================================


@router.get("/groups/", response_model=ListResponse[SupplierGroupResponse])
async def list_supplier_groups(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """List all supplier groups for the company. Filtered by emission point if header is set."""
    svc = SupplierGroupService(db)
    pagination = PaginationParams(page=page, size=size)
    groups, total = await svc.get_groups(
        company_id, pagination, is_active=is_active, point_emission_id=point_emission_id
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=[SupplierGroupResponse.from_orm_obj(g) for g in groups],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Supplier groups retrieved successfully",
    )


@router.get("/groups/{group_id}", response_model=DataResponse[SupplierGroupResponse])
async def get_supplier_group(
    group_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Get a single supplier group by ID."""
    svc = SupplierGroupService(db)
    group = await svc.get_group_by_id(group_id, company_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Supplier group not found"
        )
    return DataResponse(
        data=SupplierGroupResponse.from_orm_obj(group),
        message="Supplier group retrieved successfully",
    )


@router.post(
    "/groups/",
    response_model=DataResponse[SupplierGroupResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_supplier_group(
    group_data: SupplierGroupCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    """Create a new supplier group. Associates with the emission point from headers if provided."""
    from app.core.exceptions import ConflictException

    svc = SupplierGroupService(db)
    try:
        group = await svc.create_group(
            group_data, company_id, point_emission_id=point_emission_id
        )
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return DataResponse(
        data=SupplierGroupResponse.from_orm_obj(group),
        message="Supplier group created successfully",
    )


@router.put("/groups/{group_id}", response_model=DataResponse[SupplierGroupResponse])
async def update_supplier_group(
    group_id: int,
    group_data: SupplierGroupUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Update a supplier group."""
    from app.core.exceptions import ConflictException, NotFoundException

    svc = SupplierGroupService(db)
    try:
        group = await svc.update_group(group_id, group_data, company_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return DataResponse(
        data=SupplierGroupResponse.from_orm_obj(group),
        message="Supplier group updated successfully",
    )


@router.delete("/groups/{group_id}", response_model=DataResponse[bool])
async def delete_supplier_group(
    group_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    """Delete a supplier group. Fails if suppliers are still assigned to it."""
    from app.core.exceptions import ConflictException, NotFoundException

    svc = SupplierGroupService(db)
    try:
        await svc.delete_group(group_id, company_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return DataResponse(data=True, message="Supplier group deleted successfully")


# ===========================================================================
# Supplier Endpoints
# ===========================================================================


@router.get("/", response_model=ListResponse[SupplierResponse])
async def get_suppliers(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(
        None, description="Búsqueda por nombre, identificación o razón social"
    ),
    client_type: Optional[ClientType] = Query(
        None, description="Filtrar por tipo de cliente"
    ),
    is_taxpayer: Optional[bool] = Query(None, description="Filtrar por estado fiscal"),
    is_active: Optional[bool] = Query(None, description="Filtrar por estado activo"),
    group_id: Optional[int] = Query(None, description="Filter by supplier group ID"),
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size)
    search_params = SupplierSearch(
        search=search,
        client_type=client_type,
        is_taxpayer=is_taxpayer,
        is_active=is_active,
        group_id=group_id,
    )
    supplier_service = SupplierService(db)
    suppliers, total = await supplier_service.get_suppliers(
        company_id,
        pagination,
        search_params=search_params,
        point_emission_id=emission_point_id,
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=[SupplierResponse.model_validate(s) for s in suppliers],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de proveedores obtenida",
    )


@router.get("/{supplier_id}", response_model=DataResponse[SupplierResponse])
async def get_supplier(
    supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    supplier = await supplier_service.get_supplier_by_id(supplier_id, company_id)
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Proveedor no encontrado"
        )
    return DataResponse(
        data=SupplierResponse.model_validate(supplier), message="Proveedor obtenido"
    )


@router.post("/", response_model=DataResponse[SupplierResponse])
async def create_supplier(
    supplier_data: SupplierCreate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    supplier = await supplier_service.create_supplier(
        supplier_data, company_id, emission_point_id
    )
    return DataResponse(
        data=SupplierResponse.model_validate(supplier),
        message="Proveedor creado exitosamente",
    )


@router.put("/{supplier_id}", response_model=DataResponse[SupplierResponse])
async def update_supplier(
    supplier_id: int,
    supplier_data: SupplierUpdate,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    supplier = await supplier_service.update_supplier(
        supplier_id, supplier_data, company_id
    )
    return DataResponse(
        data=SupplierResponse.model_validate(supplier),
        message="Proveedor actualizado exitosamente",
    )


@router.delete("/{supplier_id}")
async def delete_supplier(
    supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    await supplier_service.delete_supplier(supplier_id, company_id)
    return DataResponse(data=None, message="Proveedor eliminado exitosamente")


@router.patch(
    "/{supplier_id}/deactivate", response_model=DataResponse[SupplierResponse]
)
async def deactivate_supplier(
    supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    supplier = await supplier_service.deactivate_supplier(supplier_id, company_id)
    return DataResponse(
        data=SupplierResponse.model_validate(supplier),
        message="Proveedor desactivado exitosamente",
    )


@router.patch("/{supplier_id}/activate", response_model=DataResponse[SupplierResponse])
async def activate_supplier(
    supplier_id: int,
    current_user: User = Depends(require_admin_or_vendedor),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    supplier_service = SupplierService(db)
    supplier = await supplier_service.activate_supplier(supplier_id, company_id)
    return DataResponse(
        data=SupplierResponse.model_validate(supplier),
        message="Proveedor activado exitosamente",
    )
