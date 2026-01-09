from sqlalchemy import Column, Integer, String, Numeric, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class ReceivedVoucherStatus(str, enum.Enum):
    PENDING = "pending"      # Recién importado, no procesado
    PROCESSED = "processed"  # Validado y procesado
    HOMOLOGATED = "homologated" # Items homologados con productos internos
    REGISTERED = "registered"  # Registrado en el sistema contable


class ReceivedVoucher(Base):
    __tablename__ = "received_vouchers"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    
    # Información del comprobante
    voucher_type = Column(String(50), nullable=False)  # "Factura", "Nota de Crédito", etc.
    voucher_series = Column(String(50), nullable=False)  # "001-003-000047338"
    issue_date = Column(Date, nullable=False)
    authorization_number = Column(String(64), unique=True, index=True, nullable=False)  # Clave de acceso
    authorization_date = Column(DateTime(timezone=True), nullable=False)
    emission_type = Column(String(50))
    
    # Estado y campos adicionales
    status = Column(Enum(ReceivedVoucherStatus), default=ReceivedVoucherStatus.PENDING, nullable=False)
    modified_doc = Column(String(50))
    internal_number = Column(String(50))
    purchase_type = Column(String(100))  # "Gastos S/R", "Inventario", etc.
    omission_code_product_service = Column(String(50))
    modified_document_number = Column(String(50))
    
    # Información del emisor (proveedor)
    issuer_ruc = Column(String(13), nullable=False, index=True)
    issuer_business_name = Column(String(255), nullable=False)
    establishment_address = Column(String(500), nullable=True) # dirEstablecimiento del XML
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    
    # Información del receptor
    receiver_identification = Column(String(13), nullable=False)
    
    # Montos
    value_without_taxes = Column(Numeric(12, 2), default=0, nullable=False)
    tax = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="received_vouchers")
    # establishment = relationship("Establishment", foreign_keys=[establishment_id])
    supplier = relationship("Supplier")
    items = relationship("ReceivedVoucherItem", back_populates="received_voucher", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ReceivedVoucher(id={self.id}, voucher_series='{self.voucher_series}', status='{self.status}')>"


class ReceivedVoucherItem(Base):
    __tablename__ = "received_voucher_items"
    
    id = Column(Integer, primary_key=True, index=True)
    received_voucher_id = Column(Integer, ForeignKey("received_vouchers.id"), nullable=False)
    
    # Información del item
    main_code = Column(String(50))  # Código del producto/servicio
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount = Column(Numeric(10, 2), default=0, nullable=False)
    price_without_tax = Column(Numeric(12, 2), nullable=False)
    tax_rate_percentage = Column(Numeric(5, 2), default=0, nullable=False)  # 0, 5, 15
    tax = Column(Numeric(12, 2), default=0, nullable=False)  # IVA
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True) # Homologación con producto interno
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relaciones
    received_voucher = relationship("ReceivedVoucher", back_populates="items")
    
    def __repr__(self):
        return f"<ReceivedVoucherItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"

