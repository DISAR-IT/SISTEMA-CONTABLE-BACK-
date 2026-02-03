from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class PurchaseStatus(str, enum.Enum):
    DRAFT = "draft"           # Borrador
    COMPLETED = "completed"   # Completada (Ingresada a inventario/CxP)
    CANCELLED = "cancelled"   # Cancelada (Reversada)


class Purchase(Base):
    __tablename__ = "purchases"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    # En compras, el punto de emisión puede ser interno para control, o nulo si no se usa
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    
    # Número de factura del proveedor (serie-secuencial)
    invoice_number = Column(String(20), index=True, nullable=False)
    
    # Reemplazo de client_id/seller_id por supplier_id
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    credit_type_id = Column(Integer, ForeignKey("credit_types.id"), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)
    
    # Autorización del SRI para la retención (si aplica) o número de autorización del documento de compra
    authorization_number = Column(String(64), nullable=True)
    
    # Fechas
    issue_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    payment_date = Column(Date)
    
    # Subtotales por tipo de impuesto (igual que invoice para mantener consistencia contable)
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
    status = Column(Enum(PurchaseStatus), default=PurchaseStatus.DRAFT, nullable=False)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)
    
    # Información adicional
    notes = Column(Text)
    terms_conditions = Column(Text)
    
    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="purchases")
    supplier = relationship("Supplier", back_populates="purchases")
    category = relationship("Category")
    credit_type = relationship("CreditType")
    created_by_user = relationship("User", back_populates="purchases_created") # User model need update
    items = relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry", back_populates="purchases") # JournalEntry model need update
    payment_form = relationship("PaymentForm")
    payables = relationship("AccountPayable", back_populates="purchase", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Purchase(id={self.id}, invoice_number='{self.invoice_number}', status='{self.status}')>"
    
    @property
    def is_paid(self) -> bool:
        # En compras, pagado puede significar que ya se liquidó la CxP
        # Por ahora simple check de status o lógica futura
        return False
        
    @property
    def is_completed(self) -> bool:
        return self.status == PurchaseStatus.COMPLETED


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    
    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchases.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    service_id = Column(Integer, ForeignKey("services.id")) # Generalmente se compran servicios también
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)
    
    # Detalles del item
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount_percentage = Column(Numeric(5, 2), default=0, nullable=False)
    is_transit = Column(Boolean, default=False, nullable=False)
    
    # Totales
    subtotal = Column(Numeric(12, 2), nullable=False)
    iva_amount = Column(Numeric(12, 2), default=0, nullable=False)
    ice_amount = Column(Numeric(12, 2), default=0, nullable=False)
    irbpnr_amount = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relaciones
    purchase = relationship("Purchase", back_populates="items")
    product = relationship("Product", back_populates="purchase_items") # Product model need update
    service = relationship("Service", back_populates="purchase_items") # Service model need update
    warehouse = relationship("Warehouse")
    
    def __repr__(self):
        return f"<PurchaseItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"
