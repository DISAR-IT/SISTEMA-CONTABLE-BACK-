from sqlalchemy import Column, Integer, String, Numeric, DateTime, Text, Enum, ForeignKey, Date
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.invoice import InvoiceStatus
from app.models.common import PaymentMethod


class SupplierCreditNote(Base):
    __tablename__ = "supplier_credit_notes"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    # En compras, el punto de emisión puede ser el del proveedor (si lo registramos) o nulo si no es relevante
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True) # Optional link to our establishment
    
    # Número de documento del proveedor (serie-secuencial)
    credit_note_number = Column(String(30), index=True, nullable=False) 
    
    # Documento origen: compra
    purchase_id = Column(Integer, ForeignKey("purchases.id"), nullable=True)
    document_type = Column(String(20), default="purchase", nullable=False)
    
    # Proveedor asociado
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Datos de autorización SRI (del proveedor)
    authorization_number = Column(String(64), nullable=True)
    access_code = Column(String(64), index=True, nullable=True) # Para NC emitidas por nosotros en liquidación (si aplica)
    
    no_authorization = Column(String(60))
    reason = Column(Text)
    tipo_nc = Column(String(20), nullable=False)  # "valorada", etc.
    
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
    
    # SRI Integration (Internal usage)
    sri_message = Column(Text)
    xml_content = Column(Text)
    
    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company")
    created_by_user = relationship("User")
    establishment = relationship("Establishment", foreign_keys=[point_emission_id])
    purchase = relationship("Purchase")
    supplier = relationship("Supplier")
    items = relationship("SupplierCreditNoteItem", back_populates="supplier_credit_note", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry") # Removed back_populates to avoid editing JournalEntry model for now


class SupplierCreditNoteItem(Base):
    __tablename__ = "supplier_credit_notes_items"
    
    id = Column(Integer, primary_key=True, index=True)
    supplier_credit_note_id = Column(Integer, ForeignKey("supplier_credit_notes.id"), nullable=False)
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
    
    supplier_credit_note = relationship("SupplierCreditNote", back_populates="items")
    product = relationship("Product")
    service = relationship("Service")
