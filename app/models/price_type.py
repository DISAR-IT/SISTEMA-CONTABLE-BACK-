from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class PriceType(Base):
    __tablename__ = "price_types"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="price_types")
    product_prices = relationship("ProductPrice", back_populates="price_type", cascade="all, delete-orphan")
    service_prices = relationship("ServicePrice", back_populates="price_type", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<PriceType(id={self.id}, name='{self.name}', company_id={self.company_id})>"


class ProductPrice(Base):
    __tablename__ = "product_prices"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    price_type_id = Column(Integer, ForeignKey("price_types.id", ondelete="CASCADE"), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="USD", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    product = relationship("Product", back_populates="prices")
    price_type = relationship("PriceType", back_populates="product_prices")
    
    def __repr__(self):
        return f"<ProductPrice(id={self.id}, product_id={self.product_id}, price_type_id={self.price_type_id}, price={self.price})>"


class ServicePrice(Base):
    __tablename__ = "service_prices"
    
    id = Column(Integer, primary_key=True, index=True)
    service_id = Column(Integer, ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    price_type_id = Column(Integer, ForeignKey("price_types.id", ondelete="CASCADE"), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="USD", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    service = relationship("Service", back_populates="prices")
    price_type = relationship("PriceType", back_populates="service_prices")
    
    def __repr__(self):
        return f"<ServicePrice(id={self.id}, service_id={self.service_id}, price_type_id={self.price_type_id}, price={self.price})>"

