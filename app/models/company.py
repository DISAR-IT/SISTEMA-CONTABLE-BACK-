from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Company(Base):
    __tablename__ = "companies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, index=True, nullable=False)  # Identificador único para la empresa
    ruc = Column(String(13), unique=True, index=True, nullable=False)
    address = Column(Text, nullable=False)
    phone = Column(String(20))
    email = Column(String(255))
    website = Column(String(255))
    
    # Configuración de impuestos
    iva_rate = Column(Integer, default=12, nullable=False)  # IVA 12%
    ice_rate = Column(Integer, default=0, nullable=False)   # ICE
    irbpnr_rate = Column(Integer, default=0, nullable=False) # IRBPNR
    
    # Configuración de facturación
    invoice_prefix = Column(String(10), default="001", nullable=False)
    invoice_sequence = Column(Integer, default=1, nullable=False)
    invoice_footer = Column(Text)
    
    # Configuración del sistema
    currency = Column(String(3), default="USD", nullable=False)
    language = Column(String(5), default="es", nullable=False)
    timezone = Column(String(50), default="America/Guayaquil", nullable=False)
    
    # Configuración de reportes
    logo_path = Column(String(255))
    signature_path = Column(String(255))
    
    # Estado de la empresa
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    subscription_plan = Column(String(50), default="basic", nullable=False)  # basic, premium, enterprise
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    users = relationship("User", back_populates="company")
    clients = relationship("Client", back_populates="company")
    products = relationship("Product", back_populates="company")
    services = relationship("Service", back_populates="company")
    invoices = relationship("Invoice", back_populates="company")
    product_categories = relationship("ProductCategory", back_populates="company")
    
    def __repr__(self):
        return f"<Company(id={self.id}, name='{self.name}', slug='{self.slug}')>"
