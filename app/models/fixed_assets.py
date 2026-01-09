from sqlalchemy import Column, Integer, String, Numeric, DateTime, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class DepreciationMethod(str, enum.Enum):
    STRAIGHT_LINE = "straight_line"


class FixedAsset(Base):
    __tablename__ = "fixed_assets"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    code = Column(String(50), nullable=False)
    name = Column(String(255), nullable=False)
    acquisition_date = Column(Date, nullable=False)
    acquisition_cost = Column(Numeric(14, 2), nullable=False)
    depreciation_method = Column(Enum(DepreciationMethod), default=DepreciationMethod.STRAIGHT_LINE, nullable=False)
    useful_life_years = Column(Integer, nullable=False)
    accumulated_depreciation = Column(Numeric(14, 2), default=0, nullable=False)
    residual_value = Column(Numeric(14, 2), default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company", back_populates="fixed_assets")
    account = relationship("Account")


