from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class PaymentForm(Base):
    __tablename__ = "payment_forms"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_payment_forms_company_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    code = Column(String(30), nullable=False)  # Código interno
    name = Column(String(100), nullable=False)
    description = Column(Text)
    payment_form_sri_id = Column(
        Integer, ForeignKey("payment_form_sri.id"), nullable=True
    )
    sell_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    buy_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    apply_sell = Column(Boolean, default=True, nullable=False)
    apply_get = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
    payment_form_sri = relationship("PaymentFormSRI", back_populates="payment_forms")
    sell_account = relationship("Account", foreign_keys=[sell_account_id])
    buy_account = relationship("Account", foreign_keys=[buy_account_id])
