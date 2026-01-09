from typing import Optional
from fastapi import APIRouter, Depends, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_admin, get_establishment_context, get_optional_establishment_context
from app.schemas.bank import BankCreate, BankUpdate, BankResponse
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.services.bank_service import BankService


router = APIRouter()


@router.get("/", response_model=ListResponse[BankResponse])
async def list_banks(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search term for name/code"),
    only_active: Optional[bool] = Query(None, description="Filter by active status"),
    type_gestion: Optional[str] = Query(None, description="Filter by type_gestion"),
    operation: Optional[str] = Query(None, description="Filter by operation"),
    _: object = Depends(require_admin),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size, search=search)
    service = BankService(db)
    items, total = await service.list(
        pagination=pagination,
        search=search,
        only_active=only_active,
        type_gestion=type_gestion,
        operation=operation,
        point_emission_id=emission_point_id,
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=[BankResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Banks list fetched",
    )


@router.get("/{bank_id}", response_model=DataResponse[BankResponse])
async def get_bank(
    bank_id: str,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankService(db)
    bank = await service.get_by_id(bank_id)
    if not bank:
        return DataResponse(success=False, message="Bank not found", data=None)
    return DataResponse(data=BankResponse.model_validate(bank), message="Bank fetched")


@router.post("/", response_model=DataResponse[BankResponse])
async def create_bank(
    body: BankCreate,
    _: object = Depends(require_admin),
    company_id: int = Depends(get_establishment_context), # Assumed from context
    emission_point_id: int = Depends(get_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    service = BankService(db)
    bank = await service.create(body)
    return DataResponse(data=BankResponse.model_validate(bank), message="Bank created")


@router.put("/{bank_id}", response_model=DataResponse[BankResponse])
async def update_bank(
    bank_id: str,
    body: BankUpdate,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankService(db)
    bank = await service.update(bank_id, body)
    return DataResponse(data=BankResponse.model_validate(bank), message="Bank updated")


@router.delete("/{bank_id}", response_model=DataResponse[bool])
async def delete_bank(
    bank_id: str,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankService(db)
    await service.delete(bank_id)
    return DataResponse(data=True, message="Bank deleted")


@router.post("/import", response_model=DataResponse[int])
async def import_banks_from_excel(
    file: UploadFile = File(..., description="Excel file (.xlsx) with bank records"),
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = BankService(db)
    count = await service.import_from_excel(content)
    return DataResponse(data=count, message="Banks imported")


