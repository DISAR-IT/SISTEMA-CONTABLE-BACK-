from typing import Optional
from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_company_context, require_roles_or_permission, get_establishment_context, get_optional_establishment_context
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.schemas.credit_type import CreditTypeCreate, CreditTypeUpdate, CreditTypeResponse
from app.models.user import User, UserRole
from app.services.credit_type_service import CreditTypeService


router = APIRouter()


@router.get("/", response_model=ListResponse[CreditTypeResponse])
async def list_credit_types(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    search: Optional[str] = Query(None, description="Término de búsqueda"),
    estado: Optional[str] = Query(None, description="Estado: activo|inactivo"),
    aplica_compra: Optional[bool] = Query(None, description="Filtrar por aplica_compra"),
    aplica_venta: Optional[bool] = Query(None, description="Filtrar por aplica_venta"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size, search=search)
    service = CreditTypeService(db)
    items, total = await service.list(
        company_id=company_id,
        pagination=pagination,
        search=search,
        estado=estado,
        aplica_compra=aplica_compra,
        aplica_venta=aplica_venta,
        point_emission_id=emission_point_id,
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=[CreditTypeResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Tipos de crédito obtenidos",
    )


@router.get("/{credit_type_id}", response_model=DataResponse[CreditTypeResponse])
async def get_credit_type(
    credit_type_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CreditTypeService(db)
    obj = await service.get_by_id(credit_type_id, company_id)
    if not obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de crédito no encontrado")
    return DataResponse(data=CreditTypeResponse.model_validate(obj), message="Tipo de crédito obtenido")


@router.post("/", response_model=DataResponse[CreditTypeResponse])
async def create_credit_type(
    body: CreditTypeCreate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = CreditTypeService(db)
    obj = await service.create(body, company_id, emission_point_id)
    return DataResponse(data=CreditTypeResponse.model_validate(obj), message="Tipo de crédito creado")


@router.put("/{credit_type_id}", response_model=DataResponse[CreditTypeResponse])
async def update_credit_type(
    credit_type_id: int,
    body: CreditTypeUpdate,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CreditTypeService(db)
    obj = await service.update(credit_type_id, company_id, body)
    return DataResponse(data=CreditTypeResponse.model_validate(obj), message="Tipo de crédito actualizado")


@router.delete("/{credit_type_id}", response_model=DataResponse[bool])
async def delete_credit_type(
    credit_type_id: int,
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    service = CreditTypeService(db)
    await service.delete(credit_type_id, company_id)
    return DataResponse(data=True, message="Tipo de crédito eliminado")


@router.post("/import", response_model=DataResponse[int])
async def import_credit_types_from_excel(
    file: UploadFile = File(..., description="Archivo Excel (.xlsx) con tipos de crédito"),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = CreditTypeService(db)
    count = await service.import_from_excel(company_id, content)
    return DataResponse(data=count, message="Tipos de crédito importados")


