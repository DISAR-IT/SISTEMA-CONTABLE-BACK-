from sqlalchemy import Column, Integer, String, Numeric, DateTime, Enum
from sqlalchemy.sql import func
import enum

from app.core.database import Base


class RateType(str, enum.Enum):
    specific = "specific"      # Tarifa específica (valor en USD)
    ad_valorem = "ad_valorem"  # Tarifa ad valorem (valor en %)


class ICEItem(Base):
    __tablename__ = "ice_items"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), index=True, nullable=False)
    description = Column(String(255), nullable=False)
    rate_type = Column(Enum(RateType), nullable=False)
    rate_value = Column(Numeric(12, 4), nullable=False)
    effective_year = Column(Integer, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<ICEItem(id={self.id}, code='{self.code}', rate_type='{self.rate_type}', rate_value={self.rate_value})>"


