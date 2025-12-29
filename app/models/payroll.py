from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class PayrollStatus(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"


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
    payroll_details = relationship("PayrollDetail", back_populates="employee")
    vacations = relationship("Vacation", back_populates="employee", cascade="all, delete-orphan")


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


class Payroll(Base):
    __tablename__ = "payrolls"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    period = Column(String(7), nullable=False)  # YYYY-MM
    total_gross = Column(Numeric(14, 2), default=0, nullable=False)
    total_net = Column(Numeric(14, 2), default=0, nullable=False)
    status = Column(Enum(PayrollStatus), default=PayrollStatus.DRAFT, nullable=False)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="payrolls")
    details = relationship("PayrollDetail", back_populates="payroll", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry")


class PayrollDetail(Base):
    __tablename__ = "payroll_details"

    id = Column(Integer, primary_key=True, index=True)
    payroll_id = Column(Integer, ForeignKey("payrolls.id"), nullable=False)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    gross = Column(Numeric(12, 2), nullable=False)
    deductions = Column(Numeric(12, 2), default=0, nullable=False)
    net = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    payroll = relationship("Payroll", back_populates="details")
    employee = relationship("Employee", back_populates="payroll_details")


