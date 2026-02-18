from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Boolean,
    DateTime,
    Text,
    Enum,
    ForeignKey,
    Date,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class BankAccountType(str, enum.Enum):
    CHECKING = "checking"
    SAVINGS = "savings"


class CashMovementType(str, enum.Enum):
    INCOME = "income"
    EXPENSE = "expense"


class BankAccount(Base):
    __tablename__ = "bank_accounts"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    bank_name = Column(String(100), nullable=False)
    account_number = Column(String(50), nullable=False)
    type = Column(Enum(BankAccountType), nullable=False)
    accounting_account = Column(String(255), nullable=True)
    allows_card_payment = Column(Boolean, default=False)
    is_cash = Column(Boolean, default=False)
    balance = Column(Numeric(14, 2), default=0, nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="bank_accounts")
    movements = relationship("CashMovement", back_populates="bank_account")
    account = relationship("Account")


class CashMovement(Base):
    __tablename__ = "cash_movements"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)
    type = Column(Enum(CashMovementType), nullable=False)
    reference = Column(String(100))
    description = Column(Text)
    amount = Column(Numeric(14, 2), nullable=False)
    date = Column(Date, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="cash_movements")
    bank_account = relationship("BankAccount", back_populates="movements")
