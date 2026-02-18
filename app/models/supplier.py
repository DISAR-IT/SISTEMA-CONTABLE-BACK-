from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Text,
    Enum,
    ForeignKey,
    Table,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.client import ClientType


supplier_retention_types = Table(
    "supplier_retention_types",
    Base.metadata,
    Column("supplier_id", Integer, ForeignKey("suppliers.id"), primary_key=True),
    Column(
        "retention_type_id", Integer, ForeignKey("retention_types.id"), primary_key=True
    ),
)


class SupplierGroup(Base):
    """Groups that classify suppliers. Each group can optionally link two accounting
    accounts: one for advances (prepayments) and one for discounts."""

    __tablename__ = "supplier_groups"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)

    code = Column(String(50), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # Optional accounting accounts
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    advance_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    discount_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("Company")
    establishment = relationship("Establishment", foreign_keys=[point_emission_id])
    account = relationship("Account", foreign_keys=[account_id])
    advance_account = relationship("Account", foreign_keys=[advance_account_id])
    discount_account = relationship("Account", foreign_keys=[discount_account_id])
    suppliers = relationship("Supplier", back_populates="group")

    def __repr__(self):
        return f"<SupplierGroup(id={self.id}, code='{self.code}', name='{self.name}')>"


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

    # Fiscal information
    tax_address = Column(Text)
    tax_phone = Column(String(20))
    tax_email = Column(String(255))

    # Billing configuration
    is_taxpayer = Column(Boolean, default=True, nullable=False)

    # Supplier group (optional)
    group_id = Column(Integer, ForeignKey("supplier_groups.id"), nullable=True)

    # Metadata
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("Company", back_populates="suppliers")
    group = relationship("SupplierGroup", back_populates="suppliers")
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
