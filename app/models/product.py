from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Boolean,
    DateTime,
    Text,
    Enum,
    ForeignKey,
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base
from app.models.common import TaxType


class ProductCategory(Base):
    __tablename__ = "product_categories"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, default=True, nullable=False)

    # Accounting Accounts
    purchase_iva_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    purchase_iva_0_account_id = Column(
        Integer, ForeignKey("accounts.id"), nullable=True
    )
    sale_iva_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    sale_iva_0_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    cost_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    company = relationship("Company", back_populates="product_categories")
    products = relationship("Product", back_populates="category")

    purchase_iva_account = relationship(
        "Account", foreign_keys=[purchase_iva_account_id]
    )
    purchase_iva_0_account = relationship(
        "Account", foreign_keys=[purchase_iva_0_account_id]
    )
    sale_iva_account = relationship("Account", foreign_keys=[sale_iva_account_id])
    sale_iva_0_account = relationship("Account", foreign_keys=[sale_iva_0_account_id])
    cost_account = relationship("Account", foreign_keys=[cost_account_id])

    def __repr__(self):
        return f"<ProductCategory(id={self.id}, name='{self.name}')>"


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    code = Column(String(50), index=True, nullable=False)  # Ya no es único globalmente
    barcode = Column(
        String(50), index=True
    )  # Código de barras (ya no es único globalmente)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    category_id = Column(Integer, ForeignKey("product_categories.id"), nullable=False)

    # Precios e impuestos
    unit_price = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="USD", nullable=False)

    # Configuración de impuestos
    apply_iva = Column(Boolean, default=True, nullable=False)
    apply_ice = Column(Boolean, default=False, nullable=False)
    description_ice = Column(Text)
    apply_irbpnr = Column(Boolean, default=False, nullable=False)
    tax_type = Column(
        Enum(TaxType), default=TaxType.FIFTEEN, nullable=False
    )  # Tipo de impuesto
    ice_item_id = Column(Integer, ForeignKey("ice_items.id"), nullable=True)

    # Manejo de stock
    stock_quantity = Column(Integer, default=0, nullable=False)
    min_stock = Column(Integer, default=0, nullable=False)  # Stock mínimo
    max_stock = Column(Integer)  # Stock máximo
    unit_measure = Column(String(20), default="UN", nullable=False)  # Unidad de medida

    # Peso
    peso = Column(Numeric(10, 2))  # Peso del producto

    # Configuración
    is_active = Column(Boolean, default=True, nullable=False)

    # Metadatos
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    company = relationship("Company", back_populates="products")
    category = relationship("ProductCategory", back_populates="products")
    ice_item = relationship("ICEItem", foreign_keys=[ice_item_id])
    invoice_items = relationship("InvoiceItem", back_populates="product")
    sales_note_items = relationship("SalesNoteItem", back_populates="product")
    stock_movements = relationship("ProductStockMovement", back_populates="product")
    stocks = relationship(
        "ProductStock", back_populates="product", cascade="all, delete-orphan"
    )
    prices = relationship(
        "ProductPrice", back_populates="product", cascade="all, delete-orphan"
    )
    product_suppliers = relationship(
        "ProductSupplier", back_populates="product", cascade="all, delete-orphan"
    )
    purchase_items = relationship("PurchaseItem", back_populates="product")

    def __repr__(self):
        return f"<Product(id={self.id}, code='{self.code}', name='{self.name}')>"

    @property
    def full_name(self) -> str:
        """Nombre completo del producto con código"""
        return f"{self.code} - {self.name}"

    @property
    def stock_status(self) -> str:
        """Estado del stock"""
        if self.stock_quantity <= 0:
            return "sin_stock"
        elif self.stock_quantity <= self.min_stock:
            return "stock_bajo"
        else:
            return "stock_ok"

    @property
    def needs_restock(self) -> bool:
        """Verificar si necesita reabastecimiento"""
        return self.stock_quantity <= self.min_stock

    @property
    def total_stock(self):
        """Stock total sumando todas las bodegas."""
        if not hasattr(self, "stocks") or self.stocks is None:
            return self.stock_quantity
        return sum((s.quantity or 0) for s in self.stocks)


class StockMovementType(str, enum.Enum):
    INPUT = "INPUT"  # Entrada de inventario
    OUTPUT = "OUTPUT"  # Salida de inventario
    ADJUSTMENT = "ADJUSTMENT"  # Ajuste de inventario (corrección a un nuevo stock)
    TRANSFER = "TRANSFER"  # Transferencia entre bodegas


class ProductStockMovement(Base):
    __tablename__ = "product_stock_movements"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    # type incluye INPUT, OUTPUT y ADJUSTMENT.
    # Casos de uso de ADJUSTMENT:
    # - Ajuste por diferencia física
    # - Corrección por error humano
    # - Pérdida o sobrante detectado en auditoría
    type = Column(Enum(StockMovementType), nullable=False)
    # Bodega y cantidades/costos
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)
    quantity = Column(Numeric(12, 2), nullable=False)
    balance_after = Column(Numeric(12, 2))
    cost_unit = Column(Numeric(12, 4))
    cost_total = Column(Numeric(12, 4))

    # Campo opcional para especificar tipo de ajuste (ej: "Dañado", "Robo", "Caducado")
    type_adjustment = Column(String(50), nullable=True)

    # Referencias y notas
    reference = Column(String(100))  # Referencia opcional (p. ej., número de documento)
    note = Column(Text)
    observation = Column(
        String(200), nullable=True
    )  # Observación opcional de hasta 200 caracteres
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    product = relationship("Product", back_populates="stock_movements")
    company = relationship("Company", back_populates="product_stock_movements")
    warehouse = relationship("Warehouse")


class ProductSupplier(Base):
    __tablename__ = "product_suppliers"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    purchase_price = Column(Numeric(10, 2), nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    product = relationship("Product", back_populates="product_suppliers")
    supplier = relationship("Supplier", back_populates="product_suppliers")

    def __repr__(self):
        return f"<ProductSupplier(id={self.id}, product_id={self.product_id}, supplier_id={self.supplier_id})>"


class ProductCutStatus(str, enum.Enum):
    PENDING = "PENDING"
    AUTHORIZED = "AUTHORIZED"
    CANCELLED = "CANCELLED"


class ProductCut(Base):
    __tablename__ = "product_cuts"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)

    # Warehouses
    origin_warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False)
    destination_warehouse_id = Column(
        Integer, ForeignKey("warehouses.id"), nullable=False
    )

    # Status and Authorization
    status = Column(
        Enum(ProductCutStatus), default=ProductCutStatus.PENDING, nullable=False
    )

    # Metadata
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    authorized_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    authorized_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    observations = Column(Text, nullable=True)

    # Relationships
    company = relationship("Company")
    origin_warehouse = relationship("Warehouse", foreign_keys=[origin_warehouse_id])
    destination_warehouse = relationship(
        "Warehouse", foreign_keys=[destination_warehouse_id]
    )
    created_by = relationship("User", foreign_keys=[created_by_id])
    authorized_by = relationship("User", foreign_keys=[authorized_by_id])
    items = relationship(
        "ProductCutItem", back_populates="product_cut", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<ProductCut(id={self.id}, status='{self.status}', origin_id={self.origin_warehouse_id}, dest_id={self.destination_warehouse_id})>"


class ProductCutItem(Base):
    __tablename__ = "product_cut_items"

    id = Column(Integer, primary_key=True, index=True)
    product_cut_id = Column(Integer, ForeignKey("product_cuts.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)

    # Relationships
    product_cut = relationship("ProductCut", back_populates="items")
    product = relationship("Product")

    def __repr__(self):
        return f"<ProductCutItem(id={self.id}, cut_id={self.product_cut_id}, product_id={self.product_id}, quantity={self.quantity})>"
