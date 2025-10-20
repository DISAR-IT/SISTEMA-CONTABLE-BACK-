from fastapi import APIRouter, Depends, HTTPException, status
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
    # devolver nómina actualizada
    service = PayrollService(db)
    res = await db.execute(select(Payroll).where(Payroll.id == payroll_id, Payroll.company_id == company_id))
    payroll = res.scalar_one_or_none()
    return DataResponse(data=payroll, message="Nómina contabilizada")


