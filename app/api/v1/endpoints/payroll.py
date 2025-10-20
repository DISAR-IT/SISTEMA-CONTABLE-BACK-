from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_contador, get_company_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.payroll import EmployeeCreate, EmployeeResponse, PayrollCreate, PayrollResponse
from app.services.payroll_service import PayrollService
from app.services.accounting_integration import AccountingIntegrationService
from app.models.user import User


router = APIRouter()


@router.post("/employees", response_model=DataResponse[EmployeeResponse])
async def create_employee(body: EmployeeCreate, current_user: User = Depends(require_admin_or_contador), company_id: int = Depends(get_company_context), db: AsyncSession = Depends(get_db)):
    service = PayrollService(db)
    emp = await service.create_employee(company_id, body)
    return DataResponse(data=emp, message="Empleado creado")


@router.get("/employees", response_model=ListResponse[EmployeeResponse])
async def list_employees(current_user: User = Depends(require_admin_or_contador), company_id: int = Depends(get_company_context), db: AsyncSession = Depends(get_db)):
    service = PayrollService(db)
    items = await service.list_employees(company_id)
    return ListResponse(data=items, total=len(items), page=1, size=len(items) or 1, pages=1, message="Empleados")


@router.post("/payrolls", response_model=DataResponse[PayrollResponse])
async def create_payroll(body: PayrollCreate, current_user: User = Depends(require_admin_or_contador), company_id: int = Depends(get_company_context), db: AsyncSession = Depends(get_db)):
    service = PayrollService(db)
    payroll = await service.create_payroll(company_id, body)
    return DataResponse(data=payroll, message="Nómina creada")


@router.post("/payrolls/{payroll_id}/post", response_model=DataResponse[PayrollResponse])
async def post_payroll(payroll_id: int, current_user: User = Depends(require_admin_or_contador), company_id: int = Depends(get_company_context), db: AsyncSession = Depends(get_db)):
    # Genera asiento contable de nómina y marca aprobada
    integ = AccountingIntegrationService(db)
    await integ.create_journal_from_payroll(payroll_id, company_id, current_user.id)
    # devolver nómina actualizada con detalles
    service = PayrollService(db)
    payroll = await service.get_payroll_by_id(company_id, payroll_id)
    return DataResponse(data=payroll, message="Nómina contabilizada")


@router.get("/payrolls", response_model=ListResponse[PayrollResponse])
async def list_payrolls(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayrollService(db)
    items, total = await service.list_payrolls(company_id, page, size)
    pages = (total + size - 1) // size
    return ListResponse(data=items, total=total, page=page, size=size, pages=pages, message="Lista de nóminas")


@router.get("/payrolls/{payroll_id}", response_model=DataResponse[PayrollResponse])
async def get_payroll(
    payroll_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayrollService(db)
    payroll = await service.get_payroll_by_id(company_id, payroll_id)
    if not payroll:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nómina no encontrada")
    return DataResponse(data=payroll, message="Nómina obtenida")


