from typing import Optional
from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_roles_or_permission, get_establishment_context, get_optional_establishment_context
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.schemas.category import CategoryCreate, CategoryUpdate, CategoryResponse, CategorySearch, CategoryEstado
from app.models.user import User, UserRole
from app.services.category_service import CategoryService


router = APIRouter()


@router.get("/", response_model=ListResponse[CategoryResponse])
async def list_categories(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    estado: Optional[str] = Query(None, description="Estado: activo|inactivo"),
    cash: Optional[bool] = Query(None, description="Solo efectivo"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size, search=search)
    search_params = CategorySearch(
        search=search,
        estado=estado,
        cash=cash
    )
    service = CategoryService(db)
    items, total = await service.list(
        company_id=company_id,
        pagination=pagination,
        search_params=search_params,
        point_emission_id=emission_point_id,
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=[CategoryResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Categorías obtenidas",
    )


@router.get("/{category_id}", response_model=DataResponse[CategoryResponse])
async def get_category(
    category_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    obj = await service.get_by_id(category_id, company_id)
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")
    return DataResponse(data=CategoryResponse.model_validate(obj), message="Categoría obtenida")


@router.post("/", response_model=DataResponse[CategoryResponse])
async def create_category(
    body: CategoryCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    obj = await service.create(body, company_id, emission_point_id)
    return DataResponse(data=CategoryResponse.model_validate(obj), message="Categoría creada")


@router.put("/{category_id}", response_model=DataResponse[CategoryResponse])
async def update_category(
    category_id: int,
    body: CategoryUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    obj = await service.update(category_id, company_id, body)
    return DataResponse(data=CategoryResponse.model_validate(obj), message="Categoría actualizada")


@router.delete("/{category_id}", response_model=DataResponse[bool])
async def delete_category(
    category_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CategoryService(db)
    await service.delete(category_id, company_id)
    return DataResponse(data=True, message="Categoría eliminada")


@router.post("/import", response_model=DataResponse[int])
async def import_categories_from_excel(
    file: UploadFile = File(..., description="Archivo Excel (.xlsx) con categorías"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = CategoryService(db)
    count = await service.import_from_excel(company_id, content)
    return DataResponse(data=count, message="Categorías importadas")


