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


class CategoryEstado(str, enum.Enum):
    activo = "activo"
    inactivo = "inactivo"


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("company_id", "name", name="uq_categories_company_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)

    name = Column(String(120), nullable=False, index=True)
    cash = Column(Boolean, default=False, nullable=False)
    estado = Column(Enum(CategoryEstado), default=CategoryEstado.activo, nullable=False)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    company = relationship("Company")
    account = relationship("Account")
