from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class CompanyConfig(Base):
    __tablename__ = "company_configs"
    __table_args__ = (
        UniqueConstraint('company_id', name='uq_company_configs_company_id'),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)

    obligated_contabily = Column(Boolean, default=False, nullable=False)
    itax_especial = Column(String(100))
    secuencial = Column(String(50))
    signature_path = Column(String(255))

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
