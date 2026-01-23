from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    require_admin_or_contador, get_company_context, 
    get_optional_establishment_context, get_establishment_context
)
from app.core.database import get_db
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.schemas.payroll import (
    EmployeeCreate, EmployeeResponse, EmployeeUpdate,
    PayrollCreate, PayrollResponse, 
    VacationCreate, VacationResponse, VacationSummary, VacationUpdate,
    PayrollPeriodCreate, PayrollPeriodUpdate, PayrollPeriodResponse,
    EmployeeObligationCreate, EmployeeObligationUpdate, EmployeeObligationResponse,
    ObligationMovementResponse, PayrollBulkCreate, PayrollBulkPreparationResponse,
    PayrollBulkApprove
)
from app.services.payroll_service import PayrollService
from app.services.accounting_integration import AccountingIntegrationService
from app.models.user import User


router = APIRouter()


# --- Employees ---

@router.post("/employees", response_model=DataResponse[EmployeeResponse])
async def create_employee(
    body: EmployeeCreate, 
    current_user: User = Depends(require_admin_or_contador), 
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayrollService(db)
    emp = await service.create_employee(company_id, body, point_emission_id)
    return DataResponse(data=emp, message="Empleado creado")


@router.get("/employees", response_model=ListResponse[EmployeeResponse])
async def list_employees(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_contador), 
    company_id: int = Depends(get_company_context), 
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size)
    service = PayrollService(db)
    items, total = await service.list_employees(company_id, pagination, search)
    pages = (total + size - 1) // size
    return ListResponse(data=items, total=total, page=page, size=size, pages=pages, message="Empleados")


@router.get("/employees/{employee_id}", response_model=DataResponse[EmployeeResponse])
async def get_employee(
    employee_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    service = PayrollService(db)
    emp = await service.get_employee_by_id(employee_id, company_id)
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
    return DataResponse(data=emp, message="Empleado obtenido")


@router.put("/employees/{employee_id}", response_model=DataResponse[EmployeeResponse])
async def update_employee(
    employee_id: int,
    body: EmployeeUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        emp = await service.update_employee(employee_id, company_id, body)
        return DataResponse(data=emp, message="Empleado actualizado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/employees/{employee_id}")
async def delete_employee(
    employee_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        await service.delete_employee(employee_id, company_id)
        return DataResponse(data=None, message="Empleado eliminado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# --- Payroll Periods ---

@router.post("/periods", response_model=DataResponse[PayrollPeriodResponse])
async def create_period(
    body: PayrollPeriodCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        period = await service.create_period(company_id, body, point_emission_id)
        return DataResponse(data=period, message="Periodo de nómina creado")
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("/periods", response_model=ListResponse[PayrollPeriodResponse])
async def list_periods(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size)
    service = PayrollService(db)
    items, total = await service.list_periods(company_id, pagination, point_emission_id)
    pages = (total + size - 1) // size
    return ListResponse(data=items, total=total, page=page, size=size, pages=pages, message="Periodos de nómina")


@router.put("/periods/{period_id}", response_model=DataResponse[PayrollPeriodResponse])
async def update_period(
    period_id: int,
    body: PayrollPeriodUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        period = await service.update_period(period_id, company_id, body)
        return DataResponse(data=period, message="Periodo actualizado")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# --- Employee Obligations ---

@router.post("/obligations", response_model=DataResponse[EmployeeObligationResponse])
async def create_obligation(
    body: EmployeeObligationCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        obligation = await service.create_obligation(company_id, body)
        return DataResponse(data=obligation, message="Obligación creada")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/obligations", response_model=ListResponse[EmployeeObligationResponse])
async def list_obligations(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    employee_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size)
    service = PayrollService(db)
    items, total = await service.list_obligations(company_id, pagination, employee_id, status)
    pages = (total + size - 1) // size
    return ListResponse(data=items, total=total, page=page, size=size, pages=pages, message="Obligaciones")


# --- Payrolls ---

@router.post("/payrolls", response_model=DataResponse[PayrollResponse])
async def create_payroll(
    body: PayrollCreate, 
    current_user: User = Depends(require_admin_or_contador), 
    company_id: int = Depends(get_company_context), 
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        payroll = await service.create_payroll(company_id, body, point_emission_id)
        return DataResponse(data=payroll, message="Nómina creada")
    except (NotFoundException, ConflictException) as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT if isinstance(e, ConflictException) else status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/payrolls/bulk", response_model=DataResponse[List[PayrollResponse]])
async def create_payrolls_bulk(
    body: PayrollBulkCreate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    point_emission_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        payrolls = await service.create_payrolls_bulk(company_id, body, point_emission_id)
        return DataResponse(data=payrolls, message=f"{len(payrolls)} nóminas creadas exitosamente")
    except (NotFoundException, ConflictException) as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT if isinstance(e, ConflictException) else status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

@router.post("/payrolls/approve-bulk", response_model=DataResponse[List[PayrollResponse]])
async def approve_payrolls_bulk(
    body: PayrollBulkApprove,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        payrolls = await service.approve_payrolls_bulk(company_id, body.payroll_ids)
        return DataResponse(data=payrolls, message=f"{len(payrolls)} nóminas aprobadas exitosamente")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/payrolls/prepare-bulk", response_model=DataResponse[PayrollBulkPreparationResponse])
async def prepare_bulk_payroll(
    period_id: int = Query(..., description="ID del periodo de nómina"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    try:
        service = PayrollService(db)
        data = await service.prepare_bulk_payroll_data(company_id, period_id)
        return DataResponse(data=data, message="Datos de preparación de nómina generados")
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/payrolls", response_model=ListResponse[PayrollResponse])
async def list_payrolls(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    period_id: Optional[int] = Query(None),
    employee_id: Optional[int] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    pagination = PaginationParams(page=page, size=size)
    service = PayrollService(db)
    items, total = await service.list_payrolls(
        company_id=company_id, 
        pagination=pagination, 
        period_id=period_id, 
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date
    )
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
    payroll = await service.get_payroll_by_id(payroll_id, company_id)
    if not payroll:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nómina no encontrada")
    return DataResponse(data=payroll, message="Nómina obtenida")




# --- Vacations ---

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



