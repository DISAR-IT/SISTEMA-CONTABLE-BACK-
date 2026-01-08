from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date, UniqueConstraint
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class AccountType(str, enum.Enum):
    ASSET = "ASSET"
    LIABILITY = "LIABILITY"
    EQUITY = "EQUITY"
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_accounts_company_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    code = Column(String(50), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    type = Column(Enum(AccountType), nullable=False)
    code_sri = Column(String(50), nullable=True)
    parent_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    parent = relationship("Account", remote_side=[id], back_populates="children")
    children = relationship("Account", back_populates="parent", cascade="all")
    company = relationship("Company", back_populates="accounts")
    journal_lines = relationship("JournalLine", back_populates="account")


class JournalOrigin(str, enum.Enum):
    SALE = "SALE"
    PURCHASE = "PURCHASE"
    RETENTION = "RETENTION"
    PAYROLL = "PAYROLL"
    MANUAL = "MANUAL"


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    date = Column(Date, nullable=False)
    description = Column(Text)
    reference_id = Column(Integer)
    origin = Column(Enum(JournalOrigin), default=JournalOrigin.MANUAL, nullable=False)
    total_debit = Column(Numeric(14, 2), default=0, nullable=False)
    total_credit = Column(Numeric(14, 2), default=0, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="journal_entries")
    user = relationship("User")
    lines = relationship("JournalLine", back_populates="journal_entry", cascade="all, delete-orphan")

    # Backrefs to documents (nullable FKs on docs)
    invoices = relationship("Invoice", back_populates="journal_entry")
    sales_notes = relationship("SalesNote", back_populates="journal_entry")
    credit_notes = relationship("CreditNote", back_populates="journal_entry")
    debit_notes = relationship("DebitNote", back_populates="journal_entry")
    retentions = relationship("Retention", back_populates="journal_entry")
    purchases = relationship("Purchase", back_populates="journal_entry")


class JournalLine(Base):
    __tablename__ = "journal_lines"

    id = Column(Integer, primary_key=True, index=True)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    description = Column(String(255))
    debit = Column(Numeric(14, 2), default=0, nullable=False)
    credit = Column(Numeric(14, 2), default=0, nullable=False)

    journal_entry = relationship("JournalEntry", back_populates="lines")
    account = relationship("Account", back_populates="journal_lines")


class TaxType(str, enum.Enum):
    IVA = "IVA"
    ICE = "ICE"
    IR = "IR"


class Tax(Base):
    __tablename__ = "taxes"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_taxes_company_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    code = Column(String(50), nullable=False)
    name = Column(String(255), nullable=False)
    percentage = Column(Numeric(5, 2), nullable=False)
    type = Column(Enum(TaxType), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="taxes")


class RetentionType(str, enum.Enum):
    IVA = "IVA"
    RENTA = "RENTA"


class Retention(Base):
    __tablename__ = "retentions"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    type = Column(Enum(RetentionType), nullable=False)
    base_amount = Column(Numeric(14, 2), nullable=False)
    percentage = Column(Numeric(5, 2), nullable=False)
    retained_amount = Column(Numeric(14, 2), nullable=False)
    authorization_number = Column(String(60))
    date = Column(Date, nullable=False)
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="retentions")
    journal_entry = relationship("JournalEntry", back_populates="retentions")


