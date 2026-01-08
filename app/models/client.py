from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, JSON, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class ClientType(str, enum.Enum):
    PERSONA_NATURAL = "persona_natural"
    PERSONA_JURIDICA = "persona_juridica"


class Client(Base):
    __tablename__ = "clients"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    identification = Column(String(13), index=True, nullable=False)  # Cédula o RUC (ya no es único globalmente)
    client_type = Column(Enum(ClientType), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    credit_type_id = Column(Integer, ForeignKey("credit_types.id"), nullable=True)
    fecha_nacimiento = Column(Date, nullable=True)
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
    
    # Campos legacy (mantener por compatibilidad, ahora opcionales)
    address = Column(Text, nullable=True)
    phone = Column(String(20))
    email = Column(String(255))
    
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
    company = relationship("Company", back_populates="clients")
    invoices = relationship("Invoice", back_populates="client")
    sales_notes = relationship("SalesNote", back_populates="client")
    category = relationship("Category")
    credit_type = relationship("CreditType")
    vehicles = relationship("Vehicle", back_populates="client")
    work_orders = relationship("WorkOrder", back_populates="client")
    
    def __repr__(self):
        return f"<Client(id={self.id}, identification='{self.identification}', full_name='{self.full_name}')>"
    
    @property
    def display_name(self) -> str:
        """Nombre para mostrar en facturas"""
        if self.client_type == ClientType.PERSONA_JURIDICA and self.business_name:
            return self.business_name
        return self.full_name
    
    @property
    def is_ruc(self) -> bool:
        """Verificar si es RUC (13 dígitos)"""
        return len(self.identification) == 13
    
    @property
    def is_cedula(self) -> bool:
        """Verificar si es cédula (10 dígitos)"""
        return len(self.identification) == 10
        
    @property
    def primary_address(self) -> str:
        """Obtener dirección principal"""
        if self.addresses and isinstance(self.addresses, list) and len(self.addresses) > 0:
            idx = self.primary_address_index if self.primary_address_index is not None else 0
            if 0 <= idx < len(self.addresses):
                addr = self.addresses[idx]
                if isinstance(addr, dict):
                    # Fallback if addresses stored as dict (though schema says List[str], DB might have JSON objects)
                    return addr.get("direccion", "") or addr.get("address", "") or str(addr)
                return str(addr)
        return self.address or ""
