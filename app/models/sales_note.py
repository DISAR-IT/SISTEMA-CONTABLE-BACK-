from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, Text, Enum, ForeignKey, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class SalesNoteStatus(str, enum.Enum):
    DRAFT = "draft"           # Borrador
    SENT = "sent"            # Enviada
    AUTHORIZED = "authorized" # Autorizada
    REJECTED = "rejected"    # Rechazada
    PAID = "paid"            # Pagada
    OVERDUE = "overdue"      # Vencida
    CANCELLED = "cancelled"   # Cancelada


class SalesNote(Base):
    __tablename__ = "sales_notes"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    sales_note_number = Column(String(20), index=True, nullable=False)  # Ya no es único globalmente
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    seller_id = Column(Integer, ForeignKey("sellers.id"), nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    credit_type_id = Column(Integer, ForeignKey("credit_types.id"), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False)
    # NOTA: NO se genera access_code ni no_authorization para notas de venta
    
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
    status = Column(Enum(SalesNoteStatus), default=SalesNoteStatus.DRAFT, nullable=False)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)
    
    # Información adicional
    notes = Column(Text)
    terms_conditions = Column(Text)
    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Relaciones
    company = relationship("Company", back_populates="sales_notes")
    client = relationship("Client", back_populates="sales_notes")
    seller = relationship("Seller", back_populates="sales_notes")
    category = relationship("Category")
    credit_type = relationship("CreditType")
    created_by_user = relationship("User", back_populates="sales_notes_created")
    items = relationship("SalesNoteItem", back_populates="sales_note", cascade="all, delete-orphan")
    journal_entry = relationship("JournalEntry", back_populates="sales_notes")
    payment_form = relationship("PaymentForm")
    warehouse = relationship("Warehouse")

    def __repr__(self):
        return f"<SalesNote(id={self.id}, sales_note_number='{self.sales_note_number}', status='{self.status}')>"
    
    @property
    def is_paid(self) -> bool:
        return self.status == SalesNoteStatus.PAID
    
    @property
    def is_cancelled(self) -> bool:
        return self.status == SalesNoteStatus.CANCELLED
    
    @property
    def is_overdue(self) -> bool:
        from datetime import date
        return self.status not in [SalesNoteStatus.PAID, SalesNoteStatus.CANCELLED] and self.due_date < date.today()


class SalesNoteItem(Base):
    __tablename__ = "sales_note_items"

    id = Column(Integer, primary_key=True, index=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=False)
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
    sales_note = relationship("SalesNote", back_populates="items")
    product = relationship("Product", back_populates="sales_note_items")
    service = relationship("Service", back_populates="sales_note_items")

    def __repr__(self):
        return f"<SalesNoteItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"
    
    @property
    def item_type(self) -> str:
        """Tipo de item (producto o servicio)"""
        if self.product_id:
            return "product"
        elif self.service_id:
            return "service"
        return "other"


