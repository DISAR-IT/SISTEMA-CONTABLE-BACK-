from sqlalchemy import Column, Integer, Numeric, Date, DateTime, Text, Enum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class SalesNoteStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ISSUED = "ISSUED"
    CANCELED = "CANCELED"


class SalesNote(Base):
    __tablename__ = "sales_notes"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    establishment_id = Column(Integer, ForeignKey("establishments.id"), nullable=False)

    emission_date = Column(Date, nullable=False)

    subtotal = Column(Numeric(12, 2), default=0, nullable=False)
    tax = Column(Numeric(12, 2), default=0, nullable=False)
    total = Column(Numeric(12, 2), default=0, nullable=False)

    status = Column(Enum(SalesNoteStatus), default=SalesNoteStatus.DRAFT, nullable=False)
    observation = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Relaciones
    company = relationship("Company", back_populates="sales_notes")
    client = relationship("Client")
    establishment = relationship("Establishment")
    items = relationship("SalesNoteItem", back_populates="sales_note", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<SalesNote(id={self.id}, status='{self.status}', total={self.total})>"


class SalesNoteItem(Base):
    __tablename__ = "sales_note_items"

    id = Column(Integer, primary_key=True, index=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)

    quantity = Column(Numeric(12, 2), nullable=False)
    unit_price = Column(Numeric(12, 2), nullable=False)
    discount = Column(Numeric(12, 2), default=0, nullable=False)
    tax_value = Column(Numeric(12, 2), default=0, nullable=False)
    total = Column(Numeric(12, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relaciones
    sales_note = relationship("SalesNote", back_populates="items")
    product = relationship("Product")

    def __repr__(self):
        return f"<SalesNoteItem(id={self.id}, total={self.total})>"


