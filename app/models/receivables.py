from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class AccountsReceivableStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    PARTIAL = "partial"
    CANCELLED = "cancelled"


class AccountReceivable(Base):
    __tablename__ = "accounts_receivable"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=True)
    
    receipt_number = Column(String(20), nullable=True, index=True)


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


