from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.core.database import Base


class CompanyConfig(Base):
    __tablename__ = "company_config"
    
    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(255), nullable=False)
    ruc = Column(String(13), unique=True, nullable=False)
    address = Column(Text, nullable=False)
    phone = Column(String(20))
    email = Column(String(255))
    website = Column(String(255))
    
    # Configuración de impuestos
    iva_rate = Column(Numeric(5, 2), default=12.00, nullable=False)  # IVA 12%
    ice_rate = Column(Numeric(5, 2), default=0.00, nullable=False)   # ICE
    irbpnr_rate = Column(Numeric(5, 2), default=0.00, nullable=False) # IRBPNR
    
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
    
    # Metadatos
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    def __repr__(self):
        return f"<CompanyConfig(id={self.id}, company_name='{self.company_name}', ruc='{self.ruc}')>"
