from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey
from app.models.treasury import BankAccount
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class PaymentReceipt(Base):
    __tablename__ = "payment_receipts"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=True)
    total_amount = Column(Numeric(14, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    company = relationship("Company")
    client = relationship("Client")
    items = relationship("PaymentReceiptItem", back_populates="receipt", cascade="all, delete-orphan")
    methods = relationship("PaymentReceiptMethod", back_populates="receipt", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<PaymentReceipt(id={self.id}, client_id={self.client_id}, total_amount={self.total_amount})>"


class PaymentReceiptItem(Base):
    __tablename__ = "payment_receipt_items"

    id = Column(Integer, primary_key=True, index=True)
    receipt_id = Column(Integer, ForeignKey("payment_receipts.id"), nullable=False, index=True)
    accounts_receivable_id = Column(Integer, ForeignKey("accounts_receivable.id"), nullable=False, index=True)
    amount = Column(Numeric(14, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    receipt = relationship("PaymentReceipt", back_populates="items")
    receivable = relationship("AccountReceivable")

    def __repr__(self):
        return f"<PaymentReceiptItem(id={self.id}, receipt_id={self.receipt_id}, amount={self.amount})>"


class PaymentReceiptMethod(Base):
    __tablename__ = "payment_receipt_methods"

    id = Column(Integer, primary_key=True, index=True)
    receipt_id = Column(Integer, ForeignKey("payment_receipts.id"), nullable=False, index=True)
    amount = Column(Numeric(14, 2), nullable=False)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    receipt = relationship("PaymentReceipt", back_populates="methods")
    payment_form = relationship("PaymentForm")
    bank_account = relationship("BankAccount")

    def __repr__(self):
        return f"<PaymentReceiptMethod(id={self.id}, receipt_id={self.receipt_id}, amount={self.amount})>"
