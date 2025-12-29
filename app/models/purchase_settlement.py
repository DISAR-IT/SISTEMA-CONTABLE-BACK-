from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.invoice import InvoiceStatus
from app.models.common import PaymentMethod


class PurchaseSettlement(Base):
    __tablename__ = "purchase_settlements"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    invoice_number = Column(String(20), index=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)
    # Código de acceso (49 dígitos)
    access_code = Column(String(64), unique=True, index=True)
    # Número de autorización opcional editable por endpoint
    no_authorization = Column(String(60))
    
    # Fechas
    issue_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    payment_date = Column(Date)
    
    # Subtotales por tipo de impuesto
    subtotal_15 = Column(Numeric(12, 2), default=0, nullable=False)
    subtotal_5 = Column(Numeric(12, 2), default=0, nullable=False)
    subtotal_0 = Column(Numeric(12, 2), default=0, nullable=False)
    subtotal_objeto = Column(Numeric(12, 2), default=0, nullable=False)
    subtotal_exento = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Montos de impuestos
    iva_amount_15 = Column(Numeric(12, 2), default=0, nullable=False)
    iva_amount_5 = Column(Numeric(12, 2), default=0, nullable=False)
    ice_amount = Column(String(50), default="0", nullable=False)
    irbpnr_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Totales
    discount_amount = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Estado y método de pago
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.DRAFT, nullable=False)
    payment_method = Column(Enum(PaymentMethod))
    
    # Información adicional
    notes = Column(Text)
    terms_conditions = Column(Text)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="purchase_settlements")
    supplier = relationship("Supplier", back_populates="purchase_settlements")
    created_by_user = relationship("User", back_populates="purchase_settlements_created")
    items = relationship("PurchaseSettlementItem", back_populates="purchase_settlement", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<PurchaseSettlement(id={self.id}, invoice_number='{self.invoice_number}', status='{self.status}')>"


class PurchaseSettlementItem(Base):
    __tablename__ = "purchase_settlements_items"
    
    id = Column(Integer, primary_key=True, index=True)
    purchase_settlement_id = Column(Integer, ForeignKey("purchase_settlements.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    service_id = Column(Integer, ForeignKey("services.id"))
    
    # Detalles del item
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount_percentage = Column(Numeric(5, 2), default=0, nullable=False)
    
    # Totales
    subtotal = Column(Numeric(12, 2), nullable=False)
    iva_amount = Column(Numeric(12, 2), default=0, nullable=False)
    ice_amount = Column(Numeric(12, 2), default=0, nullable=False)
    irbpnr_amount = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relaciones
    purchase_settlement = relationship("PurchaseSettlement", back_populates="items")
    product = relationship("Product")
    service = relationship("Service")
    
    def __repr__(self):
        return f"<PurchaseSettlementItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"


