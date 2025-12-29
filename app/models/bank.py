from sqlalchemy import Column, String, Boolean, DateTime, Enum, ForeignKey, Date, Integer, UniqueConstraint, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class Bank(Base):
    __tablename__ = "banks"

    # Use String(36) to represent UUID for portability without DB extensions
    id = Column(String(36), primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    name = Column(String(100), nullable=False)
    type_gestion = Column(String(50), nullable=True)
    operation = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    client_accounts = relationship("ClientBankAccount", back_populates="bank")
    # interbank links are accessible from BankInterbank via relationships


class ClientBankAccountStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    authorized = "authorized"
    rejected = "rejected"

class ClientBankAccount(Base):
    __tablename__ = "client_bank_accounts"

    # Use String(36) to represent UUID for portability without DB extensions
    id = Column(String(36), primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    bank_id = Column(String(36), ForeignKey("banks.id"), nullable=True, index=True)
    bank_interbank_id = Column(String(36), ForeignKey("bank_interbanks.id"), nullable=True, index=True)
    # Plain string type for account_type to avoid enum collisions
    account_type = Column(String(20), nullable=False)
    account_number = Column(String(30), nullable=False, index=True)
    is_interbank = Column(Boolean, default=False, nullable=False)
    registration_date = Column(Date, nullable=False)
    observaciones = Column(Text)
    status = Column(Enum(ClientBankAccountStatus), default=ClientBankAccountStatus.active, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    bank = relationship("Bank", back_populates="client_accounts")
    client = relationship("Client")
    bank_interbank = relationship("BankInterbank", foreign_keys=[bank_interbank_id])


class BankInterbank(Base):
    __tablename__ = "bank_interbanks"
    __table_args__ = (UniqueConstraint('bank_id', 'name', name='uq_bank_interbank_pair'),)

    id = Column(String(36), primary_key=True, index=True)
    bank_id = Column(String(36), ForeignKey("banks.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    name = Column(String(100), nullable=False)
    bce_code = Column(String(10), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    bank = relationship("Bank", foreign_keys=[bank_id])


