from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin_or_contador, get_company_context
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse
from app.schemas.payroll import EmployeeCreate, EmployeeResponse, PayrollCreate, PayrollResponse, VacationCreate, VacationResponse, VacationSummary, VacationUpdate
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



@router.post("/employees/{employee_id}/vacations", response_model=DataResponse[VacationResponse])
async def create_vacation(
    employee_id: int,
    body: VacationCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        vacation = await service.create_vacation(company_id, employee_id, body)
        return DataResponse(data=vacation, message="Vacaciones registradas")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("/employees/{employee_id}/vacations", response_model=ListResponse[VacationResponse])
async def list_vacations(
    employee_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        items = await service.list_vacations(company_id, employee_id)
        return ListResponse(data=items, total=len(items), page=1, size=len(items) or 1, pages=1, message="Vacaciones")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/employees/{employee_id}/vacation-summary", response_model=DataResponse[VacationSummary])
async def get_vacation_summary(
    employee_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        summary = await service.get_vacation_summary(company_id, employee_id)
        return DataResponse(data=summary, message="Resumen de vacaciones")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.put("/employees/{employee_id}/vacations/{vacation_id}", response_model=DataResponse[VacationResponse])
async def update_vacation(
    employee_id: int,
    vacation_id: int,
    body: VacationUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        updated = await service.update_vacation(company_id, employee_id, vacation_id, body)
        return DataResponse(data=updated, message="Vacación actualizada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.delete("/employees/{employee_id}/vacations/{vacation_id}")
async def delete_vacation(
    employee_id: int,
    vacation_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        await service.delete_vacation(company_id, employee_id, vacation_id)
        return DataResponse(data=None, message="Vacación eliminada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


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


