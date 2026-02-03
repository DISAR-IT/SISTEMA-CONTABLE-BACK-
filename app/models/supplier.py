from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, Table
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.client import ClientType


supplier_retention_types = Table(
    'supplier_retention_types',
    Base.metadata,
    Column('supplier_id', Integer, ForeignKey('suppliers.id'), primary_key=True),
    Column('retention_type_id', Integer, ForeignKey('retention_types.id'), primary_key=True)
)


class Supplier(Base):
    __tablename__ = "suppliers"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    identification = Column(String(13), index=True, nullable=False)
    client_type = Column(Enum(ClientType), nullable=False)
    full_name = Column(String(255), nullable=False)
    business_name = Column(String(255))
    address = Column(Text, nullable=False)
    phone = Column(String(20))
    email = Column(String(255))
    
    # Información fiscal
    tax_address = Column(Text)
    tax_phone = Column(String(20))
    tax_email = Column(String(255))
    
    # Configuración de facturación
    is_taxpayer = Column(Boolean, default=True, nullable=False)
    
    # Metadatos
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="suppliers")
    purchase_settlements = relationship("PurchaseSettlement", back_populates="supplier")
    received_vouchers = relationship("ReceivedVoucher", back_populates="supplier")
    product_suppliers = relationship("ProductSupplier", back_populates="supplier")
    purchases = relationship("Purchase", back_populates="supplier")
    retention_types = relationship("RetentionType", secondary=supplier_retention_types)
    
    def __repr__(self):
        return f"<Supplier(id={self.id}, identification='{self.identification}', full_name='{self.full_name}')>"
    
    @property
    def display_name(self) -> str:
        if self.client_type.name.lower() == "persona_juridica" and self.business_name:
            return self.business_name
        return self.full_name


