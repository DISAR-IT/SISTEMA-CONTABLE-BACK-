from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Text,
    Enum,
    ForeignKey,
    Date,
    DateTime,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class CheckStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ISSUED = "ISSUED"
    VOID = "VOID"
    CLEARED = "CLEARED"


class Check(Base):
    __tablename__ = "checks"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)

    # Bank Account from which the check is drawn
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=False)

    # Beneficiary
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)

    # Related Documents
    purchase_id = Column(Integer, ForeignKey("purchases.id"), nullable=True)
    account_payable_id = Column(
        Integer, ForeignKey("accounts_payable.id"), nullable=True
    )

    # Check Details
    check_number = Column(String(50), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    status = Column(Enum(CheckStatus), default=CheckStatus.DRAFT, nullable=False)
    notes = Column(Text)

    # Dates
    issue_date = Column(Date, nullable=False)  # Fecha de emisión escrita en el cheque
    due_date = Column(Date, nullable=False)  # Fecha de cobro
    cleared_date = Column(Date, nullable=True)  # Fecha real de cobro en banco

    # Accounting
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    # Metadata
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("Company")
    bank_account = relationship("BankAccount")
    supplier = relationship("Supplier")
    purchase = relationship("Purchase")
    account_payable = relationship("AccountPayable")
    journal_entry = relationship("JournalEntry")
    user = relationship("User")

    def __repr__(self):
        return f"<Check(id={self.id}, number='{self.check_number}', amount={self.amount}, status='{self.status}')>"

    @property
    def supplier_name(self) -> str | None:
        return self.supplier.display_name if self.supplier else None

    @property
    def bank_account_name(self) -> str | None:
        if self.bank_account:
            return f"{self.bank_account.bank_name} - {self.bank_account.account_number}"
        return None
