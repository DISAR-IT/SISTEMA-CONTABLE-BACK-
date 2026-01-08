from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Company(Base):
    __tablename__ = "companies"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, index=True, nullable=False)  # Identificador único para la empresa
    ruc = Column(String(13), unique=True, index=True, nullable=False)
    address = Column(Text, nullable=False)
    phone = Column(String(20))
    email = Column(String(255))

    # Identificador opcional para integración SRI (solo ID)
    sri_id = Column(Integer, nullable=True)
    
    # (Campos de impuestos y facturación eliminados)
    
    # Configuración del sistema
    currency = Column(String(3), default="USD", nullable=False)
    language = Column(String(5), default="es", nullable=False)
    timezone = Column(String(50), default="America/Guayaquil", nullable=False)
    
    # Configuración de reportes
    logo_path = Column(String(255))
    
    # Estado de la empresa
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    subscription_plan = Column(String(50), default="basic", nullable=False)  # basic, premium, enterprise
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    users = relationship("User", back_populates="company")
    user_companies = relationship("UserCompany", back_populates="company", cascade="all, delete-orphan")
    clients = relationship("Client", back_populates="company")
    sellers = relationship("Seller", back_populates="company")
    suppliers = relationship("Supplier", back_populates="company")
    products = relationship("Product", back_populates="company")
    product_stock_movements = relationship("ProductStockMovement", back_populates="company")
    warehouses = relationship("Warehouse", back_populates="company")
    services = relationship("Service", back_populates="company")
    invoices = relationship("Invoice", back_populates="company")
    purchase_settlements = relationship("PurchaseSettlement", back_populates="company")
    product_categories = relationship("ProductCategory", back_populates="company")
    establishments = relationship("Establishment", back_populates="company")
    # Contabilidad
    accounts = relationship("Account", back_populates="company")
    journal_entries = relationship("JournalEntry", back_populates="company")
    taxes = relationship("Tax", back_populates="company")
    retentions = relationship("Retention", back_populates="company")
    # Tesorería y bancos
    bank_accounts = relationship("BankAccount", back_populates="company")
    cash_movements = relationship("CashMovement", back_populates="company")
    # Nómina
    employees = relationship("Employee", back_populates="company")
    payrolls = relationship("Payroll", back_populates="company")
    # Activos fijos
    fixed_assets = relationship("FixedAsset", back_populates="company")
    sales_notes = relationship("SalesNote", back_populates="company")
    price_types = relationship("PriceType", back_populates="company")
    received_vouchers = relationship("ReceivedVoucher", back_populates="company")
    transits = relationship("Transit", back_populates="company")
    vehicles = relationship("Vehicle", back_populates="company")
    work_orders = relationship("WorkOrder", back_populates="company")
    oil_change_reminders = relationship("OilChangeReminder", back_populates="company")
    purchases = relationship("Purchase", back_populates="company")
    
    def __repr__(self):
        return f"<Company(id={self.id}, name='{self.name}', slug='{self.slug}')>"
