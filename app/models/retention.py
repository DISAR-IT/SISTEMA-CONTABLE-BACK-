from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    Text,
    Enum,
    ForeignKey,
    Date,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class RetentionStatus(str, enum.Enum):
    DRAFT = "draft"  # Borrador
    SENT = "sent"  # Enviada
    AUTHORIZED = "authorized"  # Autorizada
    REJECTED = "rejected"  # Rechazada


class RetentionType(Base):
    __tablename__ = "retention_types"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)  # e.g., "VAT", "Income Tax"
    percentage = Column(Numeric(5, 2), nullable=False)
    sri_code = Column(String(20), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    # Metadata
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("Company")
    point_emission = relationship("Establishment")
    account = relationship("Account", foreign_keys=[account_id])


class Retention(Base):
    __tablename__ = "retentions"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    no_authorization = Column(String(60))
    xml_content = Column(Text, nullable=True)
    payment_form_id = Column(Integer, ForeignKey("payment_forms.id"), nullable=True)

    access_code = Column(String(64), unique=True, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    purchase_id = Column(
        Integer, ForeignKey("purchases.id"), nullable=True
    )  # Associated purchase if any

    subtotal = Column(Numeric(12, 2), default=0, nullable=False)
    taxable_total = Column(Numeric(12, 2), default=0, nullable=False)  # total_imponible
    replaceable_total = Column(
        Numeric(12, 2), default=0, nullable=False
    )  # total_reponible
    iva = Column(Numeric(12, 2), default=0, nullable=False)

    issue_date = Column(Date, nullable=False)  # fecha_emision_doc
    authorized_date = Column(DateTime(timezone=True))  # fecha_autorizada
    status = Column(
        Enum(RetentionStatus), default=RetentionStatus.DRAFT, nullable=False
    )
    sri_message = Column(Text, nullable=True)

    # Contabilidad
    journal_id = Column(Integer, ForeignKey("journal_entries.id"), nullable=True)

    # Metadata
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Relationships
    company = relationship("Company")
    point_emission = relationship("Establishment")
    supplier = relationship("Supplier")
    purchase = relationship("Purchase")
    payment_form = relationship("PaymentForm")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
    journal_entry = relationship("JournalEntry", back_populates="retentions")
    items = relationship(
        "RetentionItem", back_populates="retention", cascade="all, delete-orphan"
    )


class RetentionItem(Base):
    __tablename__ = "retention_items"

    id = Column(Integer, primary_key=True, index=True)
    retention_id = Column(Integer, ForeignKey("retentions.id"), nullable=False)
    retention_type_id = Column(
        Integer, ForeignKey("retention_types.id"), nullable=False
    )
    tax_base = Column(Numeric(12, 2), nullable=False)  # Base_imponible
    percentage = Column(Numeric(5, 2), nullable=False)  # Porcentaje aplicado
    retained_value = Column(Numeric(12, 2), nullable=False)  # Valor retenido

    # Relationships
    retention = relationship("Retention", back_populates="items")
    retention_type = relationship("RetentionType")
