from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base
from app.models.common import TaxType


class ServiceCategory(str, enum.Enum):
    CONSULTORIA = "consultoria"
    DESARROLLO = "desarrollo"
    MANTENIMIENTO = "mantenimiento"
    SOPORTE = "soporte"
    CAPACITACION = "capacitacion"
    OTROS = "otros"


class Service(Base):
    __tablename__ = "services"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    code = Column(String(20), index=True, nullable=False)  # Ya no es único globalmente
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(Enum(ServiceCategory), nullable=False)
    
    # Precios e impuestos
    unit_price = Column(Numeric(10, 2), nullable=False)
    price_external = Column(Numeric(10, 2), nullable=True)  # Precio externo opcional
    currency = Column(String(3), default="USD", nullable=False)
    
    # Configuración de impuestos
    apply_iva = Column(Boolean, default=True, nullable=False)
    apply_ice = Column(Boolean, default=False, nullable=False)
    description_ice = Column(Text)
    apply_irbpnr = Column(Boolean, default=False, nullable=False)
    tax_type = Column(Enum(TaxType), default=TaxType.FIFTEEN, nullable=False)  # Tipo de impuesto
    ice_item_id = Column(Integer, ForeignKey("ice_items.id"), nullable=True)
    
    # Configuración de facturación
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Peso
    peso = Column(Numeric(10, 2))  # Peso del servicio
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="services")
    ice_item = relationship("ICEItem", foreign_keys=[ice_item_id])
    invoice_items = relationship("InvoiceItem", back_populates="service")
    purchase_items = relationship("PurchaseItem", back_populates="service")
    sales_note_items = relationship("SalesNoteItem", back_populates="service")
    prices = relationship("ServicePrice", back_populates="service", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Service(id={self.id}, code='{self.code}', name='{self.name}')>"
    
    @property
    def full_name(self) -> str:
        """Nombre completo del servicio con código"""
        return f"{self.code} - {self.name}"
