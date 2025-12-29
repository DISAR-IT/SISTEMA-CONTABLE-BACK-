import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base

class TransitStatus(str, enum.Enum):
    IN_PROCESS = "en_proceso"
    AUTHORIZED = "autorizada"

class Transit(Base):
    __tablename__ = "transits"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    invoice_number = Column(String(50), nullable=True) # "Una factura es decir el numero de esta, no quiero que tenga ninguna relacion con facturas"
    motivo = Column(Text, nullable=False)
    status = Column(String, default=TransitStatus.IN_PROCESS.value, nullable=False) # Guardamos como string o enum
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("Company", back_populates="transits")
    created_by_user = relationship("User", back_populates="transits_created")
    details = relationship("TransitDetail", back_populates="transit", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Transit(id={self.id}, invoice='{self.invoice_number}', status='{self.status}')>"

class TransitDetail(Base):
    __tablename__ = "transit_details"

    id = Column(Integer, primary_key=True, index=True)
    transit_id = Column(Integer, ForeignKey("transits.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)

    transit = relationship("Transit", back_populates="details")
    product = relationship("Product")

    def __repr__(self):
        return f"<TransitDetail(id={self.id}, product_id={self.product_id}, qty={self.quantity})>"
