from sqlalchemy import Column, Integer, String, Numeric, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.invoice import InvoiceStatus
from app.models.common import PaymentMethod


class CreditNote(Base):
    __tablename__ = "credit_notes"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    credit_note_number = Column(String(30), index=True, nullable=False)  # Autogenerado
    # Documento origen: puede ser factura o nota de venta
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=True)
    document_type = Column(String(20), nullable=False)  # "invoice" o "sales_note"
    document_number = Column(String(30), index=True, nullable=False)  # Número del documento origen
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)
    access_code = Column(String(64), unique=True, index=True)
    no_authorization = Column(String(60))
    reason = Column(Text)
    tipo_nc = Column(String(20), nullable=False)  # "valorada", etc.
    # Tipo de emisión de la factura origen de la nota de crédito
    type_emission_invoice = Column(String(20), nullable=False)
    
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
    subtotal_sin_impuestos = Column(Numeric(12, 2), default=0, nullable=False)
    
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
    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company")
    client = relationship("Client")
    created_by_user = relationship("User")
    establishment = relationship("Establishment", foreign_keys=[establishment_id])
    invoice = relationship("Invoice")
    sales_note = relationship("SalesNote")
    items = relationship("CreditNoteItem", back_populates="credit_note", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry", back_populates="credit_notes")


class CreditNoteItem(Base):
    __tablename__ = "credit_notes_items"
    
    id = Column(Integer, primary_key=True, index=True)
    credit_note_id = Column(Integer, ForeignKey("credit_notes.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    service_id = Column(Integer, ForeignKey("services.id"))
    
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
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    credit_note = relationship("CreditNote", back_populates="items")
    product = relationship("Product")
    service = relationship("Service")


