from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class CreditTypeEstado(str, enum.Enum):
    activo = "activo"
    inactivo = "inactivo"


class CreditType(Base):
    __tablename__ = "credit_types"
    __table_args__ = (
        UniqueConstraint("company_id", "name", name="uq_credit_types_company_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)

    name = Column(String(120), nullable=False, index=True)
    cuotas = Column(Integer, nullable=False, default=0)
    aplica_compra = Column(Boolean, default=False, nullable=False)
    aplica_venta = Column(Boolean, default=True, nullable=False)
    estado = Column(
        Enum(CreditTypeEstado), default=CreditTypeEstado.activo, nullable=False
    )
    orden = Column(Integer, nullable=False, default=0)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    sell_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    buy_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    company = relationship("Company")
    sell_account = relationship("Account", foreign_keys=[sell_account_id])
    buy_account = relationship("Account", foreign_keys=[buy_account_id])
