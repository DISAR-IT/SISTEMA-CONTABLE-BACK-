from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class PayrollStatus(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"


class PayrollPeriodStatus(str, enum.Enum):
    DRAFT = "draft"
    CALCULATED = "calculated"
    APPROVED = "approved"
    PAID = "paid"


class ObligationStatus(str, enum.Enum):
    ACTIVE = "active"
    PAID = "paid"
    SUSPENDED = "suspended"


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    identification = Column(String(20), nullable=False)
    position = Column(String(100))
    salary = Column(Numeric(12, 2), nullable=False)
    salary_iees = Column(Numeric(12, 2), nullable=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date)
    
    # New fields
    bank_name = Column(String(100))
    account_number = Column(String(50))
    account_type = Column(String(20)) # Ahorros/Corriente
    contract_type = Column(String(50))
    iess_contribution = Column(Boolean, default=True)
    work_hours = Column(Integer, default=8)
    has_disability_card = Column(Boolean, default=False)
    disability_type = Column(String(100))
    disability_percentage = Column(Numeric(5, 2))
    province = Column(String(100))
    canton = Column(String(100))
    parish = Column(String(100))
    utilities = Column(Boolean, default=True)
    fourteenth_salary = Column(Boolean, default=True)
    thirteenth_salary = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="employees")
    payrolls = relationship("Payroll", back_populates="employee")
    vacations = relationship("Vacation", back_populates="employee", cascade="all, delete-orphan")
    obligations = relationship("EmployeeObligation", back_populates="employee")


class Vacation(Base):
    __tablename__ = "vacations"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    days_taken = Column(Integer, nullable=False)
    observations = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    employee = relationship("Employee", back_populates="vacations")


class PayrollPeriod(Base):
    __tablename__ = "payroll_periods"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(Enum(PayrollPeriodStatus), default=PayrollPeriodStatus.DRAFT, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
    payrolls = relationship("Payroll", back_populates="payroll_period")
    obligation_movements = relationship("ObligationMovement", back_populates="payroll_period")


class EmployeeObligation(Base):
    __tablename__ = "employee_obligations"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    type = Column(String(100), nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    balance = Column(Numeric(12, 2), nullable=False)
    installments_number = Column(Integer, nullable=False)
    installment_value = Column(Numeric(12, 2), nullable=False)
    interest_rate = Column(Numeric(5, 2), nullable=True)
    start_date = Column(Date, nullable=False)
    status = Column(Enum(ObligationStatus), default=ObligationStatus.ACTIVE, nullable=False)
    observation = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    employee = relationship("Employee", back_populates="obligations")
    movements = relationship("ObligationMovement", back_populates="obligation")


class ObligationMovement(Base):
    __tablename__ = "obligation_movements"

    id = Column(Integer, primary_key=True, index=True)
    obligation_id = Column(Integer, ForeignKey("employee_obligations.id"), nullable=False)
    payroll_period_id = Column(Integer, ForeignKey("payroll_periods.id"), nullable=False)
    value = Column(Numeric(12, 2), nullable=False)
    interest = Column(Numeric(12, 2), default=0)
    installment_number = Column(Integer, nullable=False)
    previous_balance = Column(Numeric(12, 2), nullable=False)
    current_balance = Column(Numeric(12, 2), nullable=False)

    obligation = relationship("EmployeeObligation", back_populates="movements")
    payroll_period = relationship("PayrollPeriod", back_populates="obligation_movements")


class Payroll(Base):
    __tablename__ = "payrolls"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    payroll_period_id = Column(Integer, ForeignKey("payroll_periods.id"), nullable=False)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    
    total_income = Column(Numeric(14, 2), default=0, nullable=False)
    total_deductions = Column(Numeric(14, 2), default=0, nullable=False)
    total_net = Column(Numeric(14, 2), default=0, nullable=False)
    
    status = Column(Enum(PayrollStatus), default=PayrollStatus.DRAFT, nullable=False)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="payrolls")
    employee = relationship("Employee", back_populates="payrolls")
    payroll_period = relationship("PayrollPeriod", back_populates="payrolls")
    details = relationship("PayrollDetail", back_populates="payroll", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry")


class PayrollDetail(Base):
    __tablename__ = "payroll_details"

    id = Column(Integer, primary_key=True, index=True)
    payroll_id = Column(Integer, ForeignKey("payrolls.id"), nullable=False)
    
    type = Column(String(50), nullable=False) # income / deduction
    code = Column(String(50), nullable=False)
    description = Column(String(200))
    quantity = Column(Numeric(12, 2))
    value = Column(Numeric(12, 2), nullable=False)
    total = Column(Numeric(12, 2), nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    payroll = relationship("Payroll", back_populates="details")



