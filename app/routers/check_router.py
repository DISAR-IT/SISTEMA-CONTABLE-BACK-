from fastapi import APIRouter, Depends, Query, status, HTTPException
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.check import (
    CheckCreate,
    CheckResponse,
    CheckIssue,
    CheckClear,
    CheckVoid,
)
from app.models.check import CheckStatus
from app.services.check_service import CheckService
from app.schemas.common import PaginationParams, DataResponse, ListResponse

router = APIRouter()


@router.post(
    "/", response_model=DataResponse[CheckResponse], status_code=status.HTTP_201_CREATED
)
async def create_check(
    check_data: CheckCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    check = await service.create_check(
        check_data, current_user.id, current_user.company_id
    )
    return DataResponse(data=check, message="Cheque creado exitosamente")


@router.get("/", response_model=ListResponse[CheckResponse])
async def list_checks(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    status: CheckStatus = Query(None),
    supplier_id: int = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    pagination = PaginationParams(page=page, size=size)
    items, total = await service.list_checks(
        current_user.company_id, pagination, status, supplier_id
    )
    pages = (total + size - 1) // size
    return ListResponse(
        data=items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de cheques obtenida exitosamente",
    )


@router.get("/{check_id}", response_model=DataResponse[CheckResponse])
async def get_check(
    check_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    check = await service.get_check(check_id, current_user.company_id)
    return DataResponse(data=check, message="Cheque obtenido exitosamente")


@router.post("/{check_id}/issue", response_model=DataResponse[CheckResponse])
async def issue_check(
    check_id: int,
    issue_data: CheckIssue = None,  # Body optional
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    check = await service.issue_check(
        check_id, current_user.id, current_user.company_id
    )
    return DataResponse(data=check, message="Cheque emitido exitosamente")


@router.post("/{check_id}/clear", response_model=DataResponse[CheckResponse])
async def clear_check(
    check_id: int,
    clear_data: CheckClear,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    check = await service.clear_check(
        check_id, clear_data.cleared_date, current_user.id, current_user.company_id
    )
    return DataResponse(data=check, message="Cheque cobrado exitosamente")


@router.post("/{check_id}/void", response_model=DataResponse[CheckResponse])
async def void_check(
    check_id: int,
    void_data: CheckVoid,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = CheckService(db)
    check = await service.void_check(
        check_id, void_data.reason, current_user.id, current_user.company_id
    )
    return DataResponse(data=check, message="Cheque anulado exitosamente")
