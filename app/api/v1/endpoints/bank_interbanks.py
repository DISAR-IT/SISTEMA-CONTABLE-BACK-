from typing import Optional
from fastapi import APIRouter, Depends, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_admin
from app.schemas.bank_interbank import BankInterbankCreate, BankInterbankUpdate, BankInterbankResponse
from app.schemas.common import ListResponse, DataResponse, PaginationParams
from app.schemas.bank import BankResponse
from app.services.bank_interbank_service import BankInterbankService


router = APIRouter()


def relation_to_response(rel) -> BankInterbankResponse:
    return BankInterbankResponse(
        id=rel.id,
        bank_id=rel.bank_id,
        interbank_id=rel.interbank_id,
        bce_code=rel.bce_code,
        relation_type=rel.relation_type,
        is_active=rel.is_active,
        created_at=rel.created_at,
        updated_at=rel.updated_at,
        bank_name=getattr(getattr(rel, "bank", None), "name", None),
        interbank_name=getattr(getattr(rel, "interbank", None), "name", None),
    )

@router.get("/", response_model=ListResponse[BankInterbankResponse])
async def list_relations(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    bank_id: Optional[str] = Query(None, description="Filter by bank_id"),
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=page, size=size)
    service = BankInterbankService(db)
    items, total = await service.list(pagination=pagination, bank_id=bank_id)
    pages = (total + size - 1) // size
    return ListResponse(
        data=[relation_to_response(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Interbank relations list fetched",
    )


@router.get("/resolve_bank", response_model=DataResponse[str])
async def resolve_bank_id_by_interbank(
    interbank_id: str = Query(..., description="ID del banco interbancario (interbank_id)"),
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Devuelve el bank_id asociado a un interbank_id."""
    service = BankInterbankService(db)
    bank_id = await service.get_bank_id_by_interbank(interbank_id)
    if not bank_id:
        return DataResponse(success=False, message="No existe relación para ese interbank_id", data=None)
    return DataResponse(data=bank_id, message="Bank ID resuelto")




@router.post("/", response_model=DataResponse[BankInterbankResponse])
async def create_relation(
    body: BankInterbankCreate,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankInterbankService(db)
    rel = await service.create(body)
    return DataResponse(data=relation_to_response(rel), message="Interbank relation created")








@router.post("/import", response_model=DataResponse[int])
async def import_relations_from_excel(
    file: UploadFile = File(..., description="Excel file (.xlsx) with interbank relations"),
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = BankInterbankService(db)
    count = await service.import_from_excel(content)
    return DataResponse(data=count, message="Interbank relations imported")


@router.get("/banks_with_interbank", response_model=ListResponse[BankResponse])
async def list_banks_with_interbank(
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lista bancos que tienen al menos una relación interbancaria (como banco origen)."""
    service = BankInterbankService(db)
    banks = await service.list_banks_with_interbank()
    total = len(banks)
    return ListResponse(
        data=[BankResponse.model_validate(b) for b in banks],
        total=total,
        page=1,
        size=total,
        pages=1,
        message="Banks with interbank relations fetched",
    )


@router.get("/by_bank/{bank_id}", response_model=ListResponse[BankInterbankResponse])
async def list_interbanks_by_bank(
    bank_id: str,
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(10, ge=1, le=100, description="Page size"),
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lista relaciones interbancarias para un banco específico."""
    pagination = PaginationParams(page=page, size=size)
    service = BankInterbankService(db)
    items, total = await service.list(pagination=pagination, bank_id=bank_id)
    pages = (total + size - 1) // size
    return ListResponse(
        data=[relation_to_response(i) for i in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Interbank relations by bank fetched",
    )

@router.get("/{rel_id}", response_model=DataResponse[BankInterbankResponse])
async def get_relation(
    rel_id: str,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankInterbankService(db)
    rel = await service.get_by_id(rel_id)
    if not rel:
        return DataResponse(success=False, message="Interbank relation not found", data=None)
    return DataResponse(data=relation_to_response(rel), message="Interbank relation fetched")


@router.put("/{rel_id}", response_model=DataResponse[BankInterbankResponse])
async def update_relation(
    rel_id: str,
    body: BankInterbankUpdate,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankInterbankService(db)
    rel = await service.update(rel_id, body)
    return DataResponse(data=relation_to_response(rel), message="Interbank relation updated")


@router.delete("/{rel_id}", response_model=DataResponse[bool])
async def delete_relation(
    rel_id: str,
    _: object = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = BankInterbankService(db)
    await service.delete(rel_id)
    return DataResponse(data=True, message="Interbank relation deleted")


