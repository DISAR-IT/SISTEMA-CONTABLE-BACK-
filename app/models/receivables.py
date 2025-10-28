from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.invoice import PaymentMethod


class AccountsReceivableStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    PARTIAL = "partial"


class AccountReceivable(Base):
    __tablename__ = "accounts_receivable"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=True)

    date_issue = Column(Date, nullable=False)
    date_due = Column(Date, nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    balance = Column(Numeric(14, 2), nullable=False)
    status = Column(Enum(AccountsReceivableStatus), default=AccountsReceivableStatus.PENDING, nullable=False)
    currency = Column(String(3), default="USD", nullable=False)

    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
    client = relationship("Client")
    invoice = relationship("Invoice")
    sales_note = relationship("SalesNote")
    journal_entry = relationship("JournalEntry")
    payments = relationship("AccountReceivablePayment", back_populates="receivable", cascade="all, delete-orphan")


class AccountReceivablePayment(Base):
    __tablename__ = "accounts_receivable_payments"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    accounts_receivable_id = Column(Integer, ForeignKey("accounts_receivable.id"), nullable=False)
    date = Column(Date, nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    payment_method = Column(Enum(PaymentMethod), nullable=True)
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)
    cash_movement_id = Column(Integer, ForeignKey("cash_movements.id"), nullable=True)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    company = relationship("Company")
    receivable = relationship("AccountReceivable", back_populates="payments")
    bank_account = relationship("BankAccount")
    cash_movement = relationship("CashMovement")
    journal_entry = relationship("JournalEntry")


