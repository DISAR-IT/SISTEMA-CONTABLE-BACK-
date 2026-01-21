from sqlalchemy import Column, Integer, String, Date, ForeignKey, Enum, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.core.database import Base

class ReferralGuideType(str, enum.Enum):
    TRANSFERENCIA = "TRANSFERENCIA"
    VENTA = "VENTA"

class ReferralGuideStatus(str, enum.Enum):
    PROCESADO = "Procesado"
    DISTRIBUIDO = "Distribuido"
    RECIBIDO = "Recibido"

class ReferralGuideSriStatus(str, enum.Enum):
    PENDIENTE = "Pendiente"
    AUTORIZADO = "Autorizado"
    ANULADO = "Anulado"

class ReferralGuide(Base):
    __tablename__ = "referral_guides"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    
    # Datos de secuencia y emisión
    establishment_id = Column(Integer, nullable=False) # Se usará para generar el secuencial
    sequential = Column(String(20), nullable=False) # Formato: 001-001-000000001
    
    type = Column(Enum(ReferralGuideType), nullable=False)
    
    # Fechas
    issue_date = Column(Date, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    
    # Cliente y Origen/Destino
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=True)
    departure_point = Column(String(255), nullable=True)
    arrival_point = Column(String(255), nullable=True)
    
    # Movimiento de Stock
    stock_movement_id = Column(Integer, ForeignKey("product_stock_movements.id"), nullable=True)
    
    # Transporte
    plate = Column(String(20), nullable=False)
    route = Column(String(255))
    reason = Column(String(255))
    
    # Relaciones Opcionales
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=True)
    sales_note_id = Column(Integer, ForeignKey("sales_notes.id"), nullable=True)
    
    # Estado
    status = Column(Enum(ReferralGuideStatus), default=ReferralGuideStatus.PROCESADO)
    sri_status = Column(Enum(ReferralGuideSriStatus), default=ReferralGuideSriStatus.PENDIENTE)
    authorization_date = Column(Date, nullable=True)
    access_code = Column(String(49), nullable=True)
    
    # Auditoría
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relaciones
    company = relationship("Company")
    client = relationship("Client")
    stock_movement = relationship("ProductStockMovement")
    supplier = relationship("Supplier")
    invoice = relationship("Invoice")
    sales_note = relationship("SalesNote")
    created_by_user = relationship("User")
    items = relationship("ReferralGuideItem", back_populates="referral_guide", cascade="all, delete-orphan")


class ReferralGuideItem(Base):
    __tablename__ = "referral_guide_items"

    id = Column(Integer, primary_key=True, index=True)
    referral_guide_id = Column(Integer, ForeignKey("referral_guides.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    
    # Snapshot de datos del producto
    code = Column(String(50))
    name = Column(String(255))
    quantity = Column(Integer, nullable=False)
    unit_measure = Column(String(50)) # Opcional, si el producto tiene unidad

    referral_guide = relationship("ReferralGuide", back_populates="items")
    product = relationship("Product")
