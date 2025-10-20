from typing import Optional, List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.payroll import Employee, Payroll, PayrollDetail, PayrollStatus
from app.schemas.payroll import PayrollCreate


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


