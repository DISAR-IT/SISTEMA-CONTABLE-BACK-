from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Seller(Base):
    __tablename__ = "sellers"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    identification = Column(String(13), index=True, nullable=False)  # Cédula o RUC (no único globalmente)
    seller_type = Column(String(32), nullable=False)
    full_name = Column(String(255), nullable=False)
    business_name = Column(String(255))  # Para personas jurídicas
    
    # Ubicación
    province = Column(String(100))
    canton = Column(String(100))
    parish = Column(String(100))
    
    # Contactos múltiples
    addresses = Column(JSON)  # Lista de direcciones
    phones = Column(JSON)     # Lista de teléfonos
    emails = Column(JSON)     # Lista de emails
    primary_address_index = Column(Integer)
    primary_phone_index = Column(Integer)
    primary_email_index = Column(Integer)
    
    # Información fiscal
    tax_address = Column(Text)
    tax_phone = Column(String(20))
    tax_email = Column(String(255))
    
    # Configuración de facturación
    is_taxpayer = Column(Boolean, default=True, nullable=False)  # Contribuyente especial
    retention_percentage = Column(Integer, default=0, nullable=False)  # Porcentaje de retención
    
    # Metadatos
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="sellers")
    invoices = relationship("Invoice", back_populates="seller")
    sales_notes = relationship("SalesNote", back_populates="seller")
    
    def __repr__(self):
        return f"<Seller(id={self.id}, identification='{self.identification}', full_name='{self.full_name}')>"
    
    @property
    def display_name(self) -> str:
        if self.seller_type == "persona_juridica" and self.business_name:
            return self.business_name
        return self.full_name
    
    @property
    def is_ruc(self) -> bool:
        return len(self.identification) == 13
    
    @property
    def is_cedula(self) -> bool:
        return len(self.identification) == 10

