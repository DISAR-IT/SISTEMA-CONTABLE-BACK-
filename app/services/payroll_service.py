from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, or_
from sqlalchemy.orm import selectinload

from datetime import date
from dateutil.relativedelta import relativedelta
from app.core.exceptions import NotFoundException, ConflictException
from app.models.payroll import (
    Employee, Payroll, PayrollDetail, PayrollStatus, Vacation, 
    PayrollPeriod, EmployeeObligation, ObligationMovement, PayrollPeriodStatus, ObligationStatus
)
from app.schemas.payroll import (
    PayrollCreate, VacationCreate, VacationSummary, VacationResponse, VacationUpdate,
    PayrollPeriodCreate, PayrollPeriodUpdate, EmployeeObligationCreate, EmployeeObligationUpdate,
    EmployeeUpdate, PayrollBulkCreate, PayrollBulkPreparationResponse, PayrollPreparationItem,
    PayrollPreparationRubric
)
from app.schemas.common import PaginationParams


class PayrollService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _normalize_dict(self, data: dict) -> dict:
        """Normaliza todos los valores de tipo string en un diccionario aplicando strip()."""
        return {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items()}

    # Employees
    async def get_employee_by_id(self, employee_id: int, company_id: int) -> Optional[Employee]:
        result = await self.db.execute(
            select(Employee).where(Employee.id == employee_id, Employee.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list_employees(
        self, 
        company_id: int, 
        pagination: PaginationParams,
        search: Optional[str] = None
    ) -> Tuple[List[Employee], int]:
        query = select(Employee).where(Employee.company_id == company_id)
        
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    Employee.first_name.ilike(search_term),
                    Employee.last_name.ilike(search_term),
                    Employee.identification.ilike(search_term)
                )
            )
            
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        res = await self.db.execute(query)
        return res.scalars().all(), total

    async def create_employee(self, company_id: int, data, point_emission_id: Optional[int] = None) -> Employee:
        employee_data = self._normalize_dict(data.model_dump())
        emp = Employee(company_id=company_id, point_emission_id=point_emission_id, **employee_data)
        self.db.add(emp)
        await self.db.commit()
        await self.db.refresh(emp)
        return emp

    async def update_employee(self, employee_id: int, company_id: int, data: EmployeeUpdate) -> Employee:
        emp = await self.get_employee_by_id(employee_id, company_id)
        if not emp:
            raise NotFoundException("Empleado no encontrado")
            
        update_data = self._normalize_dict(data.model_dump(exclude_unset=True))
        for key, value in update_data.items():
            setattr(emp, key, value)
            
        await self.db.commit()
        await self.db.refresh(emp)
        return emp

    async def delete_employee(self, employee_id: int, company_id: int) -> bool:
        emp = await self.get_employee_by_id(employee_id, company_id)
        if not emp:
            raise NotFoundException("Empleado no encontrado")
            
        await self.db.delete(emp)
        await self.db.commit()
        return True

    # Payroll Period
    async def get_period_by_id(self, period_id: int, company_id: int) -> Optional[PayrollPeriod]:
        result = await self.db.execute(
            select(PayrollPeriod).where(PayrollPeriod.id == period_id, PayrollPeriod.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list_periods(
        self, 
        company_id: int, 
        pagination: PaginationParams,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[PayrollPeriod], int]:
        query = select(PayrollPeriod).where(PayrollPeriod.company_id == company_id)
        
        if point_emission_id:
            query = query.where(PayrollPeriod.point_emission_id == point_emission_id)
            
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.order_by(PayrollPeriod.year.desc(), PayrollPeriod.month.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        res = await self.db.execute(query)
        return res.scalars().all(), total

    async def create_period(self, company_id: int, data: PayrollPeriodCreate, point_emission_id: Optional[int] = None) -> PayrollPeriod:
        # Check if period already exists
        existing = await self.db.execute(
            select(PayrollPeriod).where(
                PayrollPeriod.company_id == company_id,
                PayrollPeriod.month == data.month,
                PayrollPeriod.year == data.year
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"Ya existe un periodo para {data.month}/{data.year}")
            
        period = PayrollPeriod(
            company_id=company_id,
            point_emission_id=point_emission_id or data.point_emission_id,
            **data.model_dump(exclude={"point_emission_id"})
        )
        self.db.add(period)
        await self.db.commit()
        await self.db.refresh(period)
        return period

    async def update_period(self, period_id: int, company_id: int, data: PayrollPeriodUpdate) -> PayrollPeriod:
        period = await self.get_period_by_id(period_id, company_id)
        if not period:
            raise NotFoundException("Periodo no encontrado")
            
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(period, key, value)
            
        await self.db.commit()
        await self.db.refresh(period)
        return period

    # Employee Obligation
    async def get_obligation_by_id(self, obligation_id: int, company_id: int) -> Optional[EmployeeObligation]:
        result = await self.db.execute(
            select(EmployeeObligation)
            .join(Employee)
            .where(EmployeeObligation.id == obligation_id, Employee.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def list_obligations(
        self, 
        company_id: int, 
        pagination: PaginationParams,
        employee_id: Optional[int] = None,
        status: Optional[str] = None
    ) -> Tuple[List[EmployeeObligation], int]:
        query = select(EmployeeObligation).join(Employee).where(Employee.company_id == company_id)
        
        if employee_id:
            query = query.where(EmployeeObligation.employee_id == employee_id)
        if status:
            query = query.where(EmployeeObligation.status == status)
            
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        res = await self.db.execute(query)
        return res.scalars().all(), total

    async def create_obligation(self, company_id: int, data: EmployeeObligationCreate) -> EmployeeObligation:
        # Validate employee
        emp = await self.get_employee_by_id(data.employee_id, company_id)
        if not emp:
            raise NotFoundException("Empleado no encontrado")
            
        obligation = EmployeeObligation(**data.model_dump())
        self.db.add(obligation)
        await self.db.commit()
        await self.db.refresh(obligation)
        return obligation

    # Payroll
    async def get_payroll_by_id(self, payroll_id: int, company_id: int) -> Optional[Payroll]:
        res = await self.db.execute(
            select(Payroll)
            .options(
                selectinload(Payroll.details),
                selectinload(Payroll.employee),
                selectinload(Payroll.payroll_period)
            )
            .where(Payroll.company_id == company_id, Payroll.id == payroll_id)
        )
        return res.scalar_one_or_none()

    async def list_payrolls(
        self, 
        company_id: int, 
        pagination: PaginationParams,
        period_id: Optional[int] = None,
        employee_id: Optional[int] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None
    ) -> Tuple[List[Payroll], int]:
        query = select(Payroll).where(Payroll.company_id == company_id)
        
        if period_id:
            query = query.where(Payroll.payroll_period_id == period_id)
        if employee_id:
            query = query.where(Payroll.employee_id == employee_id)
        
        # Filter by date range (using created_at)
        if start_date:
            query = query.where(func.date(Payroll.created_at) >= start_date)
        if end_date:
            query = query.where(func.date(Payroll.created_at) <= end_date)
            
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        
        query = query.options(
            selectinload(Payroll.details),
            selectinload(Payroll.employee),
            selectinload(Payroll.payroll_period)
        )
        query = query.order_by(Payroll.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        res = await self.db.execute(query)
        return res.scalars().all(), total

    async def create_payroll(self, company_id: int, data: PayrollCreate, point_emission_id: Optional[int] = None) -> Payroll:
        # Validate period
        period = await self.get_period_by_id(data.payroll_period_id, company_id)
        if not period:
            raise NotFoundException("Periodo de nómina no encontrado")
            
        payroll = await self._create_payroll_record(
            company_id=company_id,
            employee_id=data.employee_id,
            period_id=data.payroll_period_id,
            status=data.status,
            details=data.details,
            point_emission_id=point_emission_id or data.point_emission_id
        )
        await self.db.commit()
        await self.db.refresh(payroll)
        return await self.get_payroll_by_id(payroll.id, company_id)

    async def create_payrolls_bulk(self, company_id: int, data: PayrollBulkCreate, point_emission_id: Optional[int] = None) -> List[Payroll]:
        # Validate period
        period = await self.get_period_by_id(data.payroll_period_id, company_id)
        if not period:
            raise NotFoundException("Periodo de nómina no encontrado")
            
        results = []
        for item in data.items:
            payroll = await self._create_payroll_record(
                company_id=company_id,
                employee_id=item.employee_id,
                period_id=data.payroll_period_id,
                status=item.status,
                details=item.details,
                point_emission_id=point_emission_id or data.point_emission_id
            )
            results.append(payroll)
            
        await self.db.commit()
        
        # Refresh and return
        final_payrolls = []
        for p in results:
            await self.db.refresh(p)
            final_payrolls.append(await self.get_payroll_by_id(p.id, company_id))
            
        return final_payrolls

    async def approve_payrolls_bulk(self, company_id: int, payroll_ids: List[int]) -> List[Payroll]:
        # Fetch payrolls with details
        query = select(Payroll).options(selectinload(Payroll.details)).where(
            Payroll.company_id == company_id,
            Payroll.id.in_(payroll_ids)
        )
        payrolls = (await self.db.execute(query)).scalars().all()
        
        if not payrolls:
            raise NotFoundException("No se encontraron nóminas para aprobar")

        period_ids = set()
        
        for payroll in payrolls:
            if payroll.status == PayrollStatus.APPROVED:
                continue
                
            payroll.status = PayrollStatus.APPROVED
            period_ids.add(payroll.payroll_period_id)
            
            # Process Obligations
            # Find deductions in payroll details
            deductions = [d for d in payroll.details if d.type == 'deduction']
            
            for deduction in deductions:
                # Find matching active obligation for this employee and type (code)
                obligation = await self.db.execute(
                    select(EmployeeObligation).where(
                        EmployeeObligation.employee_id == payroll.employee_id,
                        func.lower(EmployeeObligation.type) == func.lower(deduction.code), # Match code with obligation type (case insensitive)
                        EmployeeObligation.status == ObligationStatus.ACTIVE
                    )
                )
                obligation = obligation.scalar_one_or_none()
                
                if obligation:
                    # Create Movement
                    movement = ObligationMovement(
                        obligation_id=obligation.id,
                        payroll_period_id=payroll.payroll_period_id,
                        value=deduction.total,
                        interest=0, # Assuming interest is already calculated or 0 for now
                        installment_number=obligation.installments_number - int((obligation.balance - deduction.total) / obligation.installment_value), # Estimate
                        previous_balance=obligation.balance,
                        current_balance=obligation.balance - deduction.total
                    )
                    self.db.add(movement)
                    
                    # Update Obligation Balance
                    obligation.balance -= deduction.total
                    if obligation.balance <= 0:
                        obligation.balance = 0
                        obligation.status = ObligationStatus.PAID
                    
                    self.db.add(obligation)

        # Update Periods to PAID if pertinent (Logic: if approving payrolls, maybe close period? 
        # Or just let user close it separately? Requirement says "periodo quede como pagado")
        # Let's update the status of involved periods to PAID
        if period_ids:
            periods_query = select(PayrollPeriod).where(PayrollPeriod.id.in_(period_ids))
            periods = (await self.db.execute(periods_query)).scalars().all()
            for period in periods:
                period.status = PayrollPeriodStatus.PAID
                self.db.add(period)

        await self.db.commit()
        
        # Refresh results
        approved_payrolls = []
        for p in payrolls:
             await self.db.refresh(p)
             approved_payrolls.append(await self.get_payroll_by_id(p.id, company_id))
             
        return approved_payrolls

    async def _create_payroll_record(self, company_id: int, employee_id: int, period_id: int, status: str, details: list, point_emission_id: Optional[int] = None) -> Payroll:
        # Validate employee
        emp = await self.get_employee_by_id(employee_id, company_id)
        if not emp:
            raise NotFoundException(f"Empleado {employee_id} no encontrado")
            
        # Check if already exists for this employee and period
        existing = await self.db.execute(
            select(Payroll).where(
                Payroll.payroll_period_id == period_id,
                Payroll.employee_id == employee_id
            )
        )
        if existing.scalar_one_or_none():
             raise ConflictException(f"Ya existe una nómina para el empleado {employee_id} en este periodo")

        payroll = Payroll(
            company_id=company_id,
            point_emission_id=point_emission_id,
            payroll_period_id=period_id,
            employee_id=employee_id,
            status=status
        )
        self.db.add(payroll)
        await self.db.flush()

        total_income = 0
        total_deductions = 0
        for d in details:
            det = PayrollDetail(
                payroll_id=payroll.id,
                type=d.type,
                code=d.code,
                description=d.description,
                quantity=d.quantity,
                value=d.value,
                total=d.total,
            )
            if d.type == "income":
                total_income += d.total
            else:
                total_deductions += d.total
            self.db.add(det)

        payroll.total_income = total_income
        payroll.total_deductions = total_deductions
        payroll.total_net = total_income - total_deductions
        
        return payroll

    # Vacation Management
    async def create_vacation(self, company_id: int, employee_id: int, data: VacationCreate) -> Vacation:
        emp = await self.get_employee_by_id(employee_id, company_id)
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
        emp = await self.get_employee_by_id(employee_id, company_id)
        if not emp:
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

        now_date = date.today()
        reference_date = emp.end_date if emp.end_date else now_date
            
        rd = relativedelta(reference_date, emp.start_date)
        years_worked_str = f"{rd.years} años, {rd.months} meses, {rd.days} días"
        
        total_days_worked = (reference_date - emp.start_date).days
        accumulated_days = (total_days_worked / 365) * 15
        taken_days = sum(v.days_taken for v in emp.vacations)
        available_days = accumulated_days - taken_days
        
        vacations_response = [VacationResponse.model_validate(v) for v in emp.vacations]
        vacations_response.sort(key=lambda x: x.start_date, reverse=True)

        return VacationSummary(
            years_worked_str=years_worked_str,
            accumulated_days=round(accumulated_days, 2),
            taken_days=taken_days,
            available_days=round(available_days, 2),
            vacations=vacations_response
        )

    async def update_vacation(self, company_id: int, employee_id: int, vacation_id: int, data: VacationUpdate) -> Vacation:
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
            
        for key, value in fields.items():
            setattr(vacation, key, value)
            
        if "start_date" in fields or "end_date" in fields:
            days_taken = (vacation.end_date - vacation.start_date).days + 1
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

    async def prepare_bulk_payroll_data(self, company_id: int, period_id: int) -> PayrollBulkPreparationResponse:
        # Validate period
        period = await self.get_period_by_id(period_id, company_id)
        if not period:
            raise NotFoundException("Periodo de nómina no encontrado")
            
        # Get all employees for this company
        result = await self.db.execute(
            select(Employee).where(Employee.company_id == company_id)
        )
        employees = result.scalars().all()
        
        # Get all active obligations for these employees
        result = await self.db.execute(
            select(EmployeeObligation)
            .where(
                EmployeeObligation.employee_id.in_([e.id for e in employees] if employees else []),
                EmployeeObligation.status == ObligationStatus.ACTIVE
            )
        )
        all_obligations = result.scalars().all()
        
        # Group obligations by employee
        emp_obligations = {}
        for obj in all_obligations:
            if obj.employee_id not in emp_obligations:
                emp_obligations[obj.employee_id] = []
            emp_obligations[obj.employee_id].append(obj)

        preparation_items = []
        for emp in employees:
            # Basic Calculations
            salary = emp.salary or 0
            salary_iees = emp.salary_iees or salary # Fallback to salary if iees is not set
            hourly_value = round(salary / 240, 2) if salary else 0 # 30 days * 8 hours
            daily_value = round(salary / 30, 2) if salary else 0
            
            # 1. Suggested Details (Rubrics)
            suggested_details = []
            
            # --- Incomes ---
            # Sueldo Base
            suggested_details.append(PayrollPreparationRubric(
                type="income",
                code="SUELDO",
                description="Sueldo Mensual",
                value=salary,
                total=salary,
                quantity=1
            ))
            
            # Extra hours placeholders
            suggested_details.append(PayrollPreparationRubric(
                type="income",
                code="HEXTRA50",
                description="Horas Extra 50%",
                value=round(float(hourly_value) * 1.5, 2),
                total=0,
                quantity=0
            ))
            suggested_details.append(PayrollPreparationRubric(
                type="income",
                code="HEXTRA100",
                description="Horas Extra 100%",
                value=round(float(hourly_value) * 2.0, 2),
                total=0,
                quantity=0
            ))
            
            # --- Deductions ---
            # IESS (9.45%)
            if emp.iess_contribution:
                iess_value = round(float(salary_iees) * 0.0945, 2)
                suggested_details.append(PayrollPreparationRubric(
                    type="deduction",
                    code="IESS",
                    description="Aporte IESS 9.45%",
                    value=iess_value,
                    total=iess_value,
                    quantity=1
                ))
            
            # Obligations (Anticipos / Préstamos)
            employee_objs = emp_obligations.get(emp.id, [])
            for obj in employee_objs:
                val = min(obj.installment_value, obj.balance)
                suggested_details.append(PayrollPreparationRubric(
                    type="deduction",
                    code=obj.type.upper().replace(" ", "_"),
                    description=f"Cuota - {obj.type}",
                    value=val,
                    total=val,
                    quantity=1
                ))

            # Add to main response
            preparation_items.append(PayrollPreparationItem(
                employee_id=emp.id,
                first_name=emp.first_name,
                last_name=emp.last_name,
                identification=emp.identification,
                salary=salary,
                salary_iees=salary_iees,
                iess_contribution=emp.iess_contribution or False,
                hourly_value=hourly_value,
                daily_value=daily_value,
                monthly_value=salary,
                days_worked=30,
                suggested_details=suggested_details,
                obligations=employee_objs # Original objects for reference
            ))

        return PayrollBulkPreparationResponse(
            employees=preparation_items
        )



