from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey
from app.models.treasury import BankAccount
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class BillPayment(Base):
    __tablename__ = "bill_payments"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=True)
    total_amount = Column(Numeric(14, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    company = relationship("Company")
    supplier = relationship("Supplier")
    items = relationship("BillPaymentItem", back_populates="payment", cascade="all, delete-orphan")
    methods = relationship("BillPaymentMethod", back_populates="payment", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<BillPayment(id={self.id}, supplier_id={self.supplier_id}, total_amount={self.total_amount})>"


class BillPaymentItem(Base):
    __tablename__ = "bill_payment_items"

    id = Column(Integer, primary_key=True, index=True)
    bill_payment_id = Column(Integer, ForeignKey("bill_payments.id"), nullable=False, index=True)
    accounts_payable_id = Column(Integer, ForeignKey("accounts_payable.id"), nullable=False, index=True)
    amount = Column(Numeric(14, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    payment = relationship("BillPayment", back_populates="items")
    payable = relationship("AccountPayable")

    def __repr__(self):
        return f"<BillPaymentItem(id={self.id}, bill_payment_id={self.bill_payment_id}, amount={self.amount})>"


class BillPaymentMethod(Base):
    __tablename__ = "bill_payment_methods"

    id = Column(Integer, primary_key=True, index=True)
    bill_payment_id = Column(Integer, ForeignKey("bill_payments.id"), nullable=False, index=True)
    amount = Column(Numeric(14, 2), nullable=False)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)
    bank_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    payment = relationship("BillPayment", back_populates="methods")
    payment_form = relationship("PaymentForm")
    bank_account = relationship("BankAccount")

    def __repr__(self):
        return f"<BillPaymentMethod(id={self.id}, bill_payment_id={self.bill_payment_id}, amount={self.amount})>"
