from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.common import PaymentMethod


class AccountsPayableStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    PARTIAL = "partial"


class AccountPayable(Base):
    __tablename__ = "accounts_payable"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    purchase_settlement_id = Column(Integer, ForeignKey("purchase_settlements.id"), nullable=True)

    date_issue = Column(Date, nullable=False)
    date_due = Column(Date, nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    balance = Column(Numeric(14, 2), nullable=False)
    status = Column(Enum(AccountsPayableStatus), default=AccountsPayableStatus.PENDING, nullable=False)
    currency = Column(String(3), default="USD", nullable=False)

    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
    supplier = relationship("Supplier")
    purchase_settlement = relationship("PurchaseSettlement")
    journal_entry = relationship("JournalEntry")
    payments = relationship("AccountPayablePayment", back_populates="payable", cascade="all, delete-orphan")


class AccountPayablePayment(Base):
    __tablename__ = "accounts_payable_payments"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    accounts_payable_id = Column(Integer, ForeignKey("accounts_payable.id"), nullable=False)
    date = Column(Date, nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    payment_method = Column(Enum(PaymentMethod), nullable=True)
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)
    cash_movement_id = Column(Integer, ForeignKey("cash_movements.id"), nullable=True)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    company = relationship("Company")
    payable = relationship("AccountPayable", back_populates="payments")
    bank_account = relationship("BankAccount")
    cash_movement = relationship("CashMovement")
    journal_entry = relationship("JournalEntry")


