from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from datetime import date
from dateutil.relativedelta import relativedelta
from app.core.exceptions import NotFoundException, ConflictException
from app.models.payroll import Employee, Payroll, PayrollDetail, PayrollStatus, Vacation
from app.schemas.payroll import PayrollCreate, VacationCreate, VacationSummary, VacationResponse, VacationUpdate


class PayrollService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Employees
    async def create_employee(self, company_id: int, data) -> Employee:
        emp = Employee(company_id=company_id, **data.model_dump())
        self.db.add(emp)
        await self.db.commit()
        await self.db.refresh(emp)
        return emp

    async def list_employees(self, company_id: int) -> List[Employee]:
        res = await self.db.execute(select(Employee).where(Employee.company_id == company_id))
        return res.scalars().all()

    # Payroll
    async def get_payroll_by_id(self, company_id: int, payroll_id: int) -> Optional[Payroll]:
        res = await self.db.execute(
            select(Payroll)
            .options(selectinload(Payroll.details))
            .where(Payroll.company_id == company_id, Payroll.id == payroll_id)
        )
        return res.scalar_one_or_none()

    async def list_payrolls(self, company_id: int, page: int, size: int) -> Tuple[List[Payroll], int]:
        base_q = (
            select(Payroll)
            .options(selectinload(Payroll.details))
            .where(Payroll.company_id == company_id)
            .order_by(Payroll.period.desc(), Payroll.id.desc())
        )
        count_q = select(func.count()).select_from(base_q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = base_q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def create_payroll(self, company_id: int, data: PayrollCreate) -> Payroll:
        payroll = Payroll(company_id=company_id, period=data.period, status=data.status)
        self.db.add(payroll)
        await self.db.flush()

        total_gross = 0
        total_net = 0
        for d in data.details:
            # Validate employee belongs to company
            res = await self.db.execute(select(Employee).where(Employee.id == d.employee_id, Employee.company_id == company_id))
            emp = res.scalar_one_or_none()
            if not emp:
                raise NotFoundException("Empleado no encontrado en la empresa")

            det = PayrollDetail(
                payroll_id=payroll.id,
                employee_id=d.employee_id,
                gross=d.gross,
                deductions=d.deductions,
                net=d.net,
            )
            total_gross += d.gross
            total_net += d.net
            self.db.add(det)

        payroll.total_gross = total_gross
        payroll.total_net = total_net
        await self.db.commit()
        # Devolver con detalles eager-loaded para evitar lazy load en respuesta
        loaded = await self.get_payroll_by_id(company_id, payroll.id)
        return loaded if loaded else payroll
    # Vacation Management
    async def create_vacation(self, company_id: int, employee_id: int, data: VacationCreate) -> Vacation:
        # Validate employee
        res = await self.db.execute(select(Employee).where(Employee.id == employee_id, Employee.company_id == company_id))
        emp = res.scalar_one_or_none()
        if not emp:
            raise NotFoundException("Empleado no encontrado")

        days_taken = (data.end_date - data.start_date).days + 1
        if days_taken <= 0:
            raise ConflictException("La fecha de fin debe ser posterior o igual a la de inicio")

        vacation = Vacation(
            employee_id=employee_id,
            start_date=data.start_date,
            end_date=data.end_date,
            days_taken=days_taken,
            observations=data.observations
        )
        self.db.add(vacation)
        await self.db.commit()
        await self.db.refresh(vacation)
        return vacation

    async def list_vacations(self, company_id: int, employee_id: int) -> List[Vacation]:
        # Validate employee first? Optional, but safer
        res = await self.db.execute(select(Employee).where(Employee.id == employee_id, Employee.company_id == company_id))
        if not res.scalar_one_or_none():
             raise NotFoundException("Empleado no encontrado")
             
        query = select(Vacation).where(Vacation.employee_id == employee_id).order_by(Vacation.start_date.desc())
        res = await self.db.execute(query)
        return res.scalars().all()

    async def get_vacation_summary(self, company_id: int, employee_id: int) -> VacationSummary:
        res = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.vacations))
            .where(Employee.id == employee_id, Employee.company_id == company_id)
        )
        emp = res.scalar_one_or_none()
        if not emp:
            raise NotFoundException("Empleado no encontrado")

        # Calculate tenure
        now_date = date.today()
        if emp.end_date:
            reference_date = emp.end_date 
        else:
            reference_date = now_date
            
        rd = relativedelta(reference_date, emp.start_date)
        years_worked_str = f"{rd.years} años, {rd.months} meses, {rd.days} días"
        
        # Calculate accumulated days (15 per year approx)
        # Using exact calculation: (days worked / 365) * 15
        total_days_worked = (reference_date - emp.start_date).days
        accumulated_days = (total_days_worked / 365) * 15
        
        # Calculate taken days
        taken_days = sum(v.days_taken for v in emp.vacations)
        
        available_days = accumulated_days - taken_days
        
        vacations_response = [VacationResponse.model_validate(v) for v in emp.vacations]
        # Sort if needed, but list_vacations handles sorting usually. 
        # Here we just dump existing loaded relationship which might not be ordered.
        vacations_response.sort(key=lambda x: x.start_date, reverse=True)

        return VacationSummary(
            years_worked_str=years_worked_str,
            accumulated_days=round(accumulated_days, 2),
            taken_days=taken_days,
            available_days=round(available_days, 2),
            vacations=vacations_response
        )

    async def update_vacation(self, company_id: int, employee_id: int, vacation_id: int, data: VacationUpdate) -> Vacation:
        # Find vacation ensuring it belongs to employee and company (via employee)
        query = (
            select(Vacation)
            .join(Employee)
            .where(
                Vacation.id == vacation_id,
                Vacation.employee_id == employee_id,
                Employee.company_id == company_id
            )
        )
        res = await self.db.execute(query)
        vacation = res.scalar_one_or_none()
        
        if not vacation:
            raise NotFoundException("Vacación no encontrada")

        fields = data.model_dump(exclude_unset=True)
        if not fields:
            return vacation
            
        # Update fields
        for key, value in fields.items():
            setattr(vacation, key, value)
            
        # Recalculate days if dates changed
        if "start_date" in fields or "end_date" in fields:
            # Re-read if partially updated, otherwise usage of existing attr is fine
            start = vacation.start_date
            end = vacation.end_date
            
            days_taken = (end - start).days + 1
            if days_taken <= 0:
                 raise ConflictException("La fecha de fin debe ser posterior o igual a la de inicio")
            vacation.days_taken = days_taken
            
        await self.db.commit()
        await self.db.refresh(vacation)
        return vacation

    async def delete_vacation(self, company_id: int, employee_id: int, vacation_id: int) -> bool:
        query = (
            select(Vacation)
            .join(Employee)
            .where(
                Vacation.id == vacation_id,
                Vacation.employee_id == employee_id,
                Employee.company_id == company_id
            )
        )
        res = await self.db.execute(query)
        vacation = res.scalar_one_or_none()
        
        if not vacation:
            raise NotFoundException("Vacación no encontrada")
            
        await self.db.delete(vacation)
        await self.db.commit()
        return True


