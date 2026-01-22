from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base
from sqlalchemy.orm import relationship


class InvoiceStatus(str, enum.Enum):
    DRAFT = "draft"           # Borrador
    SENT = "sent"            # Enviada
    AUTHORIZED = "authorized" # Autorizada
    REJECTED = "rejected"    # Rechazada
    PAID = "paid"            # Pagada
    OVERDUE = "overdue"      # Vencida
    CANCELLED = "cancelled"   # Cancelada


class Invoice(Base):
    __tablename__ = "invoices"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    invoice_number = Column(String(20), index=True, nullable=False)  # Ya no es único globalmente
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    seller_id = Column(Integer, ForeignKey("sellers.id"), nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    credit_type_id = Column(Integer, ForeignKey("credit_types.id"), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)
    # Código de acceso (49 dígitos) para procesos de firma electrónica o consulta
    access_code = Column(String(64), unique=True, index=True)
    # XML firmado devuelto por el servicio de firma (almacenado para consulta/descarga)
    xml_content = Column(Text, nullable=True)
    # Motivo del error devuelto por SRI/microservicio (p.ej. sriMessages)
    reason_error = Column(Text, nullable=True)
    # Número de autorización (cuando aplique). Campo opcional editable por endpoint dedicado
    no_authorization = Column(String(60))
    credit_number = Column(Integer, nullable=True) # Número de créditos
    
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
    ice_amount = Column(String(50), default="0", nullable=False)  # Puede ser string o número
    irbpnr_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Totales
    discount_amount = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Estado y método de pago
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.DRAFT, nullable=False)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)
    client_bank_account_id = Column(String(36), ForeignKey("client_bank_accounts.id"), nullable=True)
    
    # Información adicional
    notes = Column(Text)
    terms_conditions = Column(Text)
    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="invoices")
    client = relationship("Client", back_populates="invoices")
    seller = relationship("Seller", back_populates="invoices")
    category = relationship("Category")
    credit_type = relationship("CreditType")
    created_by_user = relationship("User", back_populates="invoices_created")
    client_bank_account = relationship("ClientBankAccount")
    items = relationship("InvoiceItem", back_populates="invoice", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry", back_populates="invoices")
    payment_form = relationship("PaymentForm")
    
    def __repr__(self):
        return f"<Invoice(id={self.id}, invoice_number='{self.invoice_number}', status='{self.status}')>"
    
    @property
    def is_paid(self) -> bool:
        return self.status == InvoiceStatus.PAID
    
    @property
    def is_cancelled(self) -> bool:
        return self.status == InvoiceStatus.CANCELLED
    
    @property
    def is_overdue(self) -> bool:
        from datetime import date
        return self.status not in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED] and self.due_date < date.today()


class InvoiceItem(Base):
    __tablename__ = "invoice_items"
    
    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    service_id = Column(Integer, ForeignKey("services.id"))
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)
    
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
    invoice = relationship("Invoice", back_populates="items")
    product = relationship("Product", back_populates="invoice_items")
    service = relationship("Service", back_populates="invoice_items")
    warehouse = relationship("Warehouse")
    
    def __repr__(self):
        return f"<InvoiceItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"
    
    @property
    def item_type(self) -> str:
        """Tipo de item (producto o servicio)"""
        if self.product_id:
            return "product"
        elif self.service_id:
            return "service"
        return "other"
