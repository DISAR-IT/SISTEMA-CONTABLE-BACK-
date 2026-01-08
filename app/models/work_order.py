from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from typing import Optional
from app.core.database import Base


class WorkOrderStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BILLED = "billed"


class WorkOrder(Base):
    __tablename__ = "work_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    work_order_number = Column(String(50), nullable=False, index=True)
    
    # Relaciones principales
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, index=True)
    technician_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Fechas y tiempos
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=True)
    duration_minutes = Column(Integer, nullable=True)  # Calculado automáticamente
    
    # Estado
    status = Column(Enum(WorkOrderStatus), default=WorkOrderStatus.IN_PROGRESS, nullable=False)
    
    # Totales
    total_products = Column(Numeric(12, 2), default=0, nullable=False)
    total_services = Column(Numeric(12, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), default=0, nullable=False)
    
    # Información adicional
    mileage_at_service = Column(Numeric(10, 2), nullable=True)  # Kilometraje al momento del servicio
    notes = Column(Text, nullable=True)  # Notas generales
    technical_notes = Column(Text, nullable=True)  # Notas técnicas del servicio
    evidences = Column(JSON, nullable=True)  # URLs de imágenes como evidencia (array de strings)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="work_orders")
    client = relationship("Client", back_populates="work_orders")
    vehicle = relationship("Vehicle", back_populates="work_orders")
    technician = relationship("User", foreign_keys=[technician_id])
    items = relationship("WorkOrderItem", back_populates="work_order", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<WorkOrder(id={self.id}, work_order_number='{self.work_order_number}', status='{self.status}')>"
    
    def calculate_duration(self):
        """Calculate duration in minutes if start_time and end_time are set"""
        if self.start_time and self.end_time:
            delta = self.end_time - self.start_time
            self.duration_minutes = int(delta.total_seconds() / 60)
        return self.duration_minutes
    
    def get_duration_display(self) -> Optional[dict]:
        """Get duration in a human-readable format (hours/days)"""
        if not self.duration_minutes:
            return None
        
        total_hours = self.duration_minutes / 60.0
        
        if total_hours >= 24:
            days = int(total_hours // 24)
            hours = round(total_hours % 24, 2)
            return {
                "days": days,
                "hours": hours,
                "total_hours": round(total_hours, 2),
                "display": f"{days} día(s), {hours} hora(s)" if hours > 0 else f"{days} día(s)"
            }
        else:
            return {
                "days": 0,
                "hours": round(total_hours, 2),
                "total_hours": round(total_hours, 2),
                "display": f"{round(total_hours, 2)} hora(s)"
            }
    
    def calculate_totals(self):
        """Calculate totals from items"""
        if not self.items:
            self.total_products = 0
            self.total_services = 0
            self.total_amount = 0
            return
        
        total_products = 0
        total_services = 0
        
        for item in self.items:
            if item.product_id:
                total_products += float(item.total_amount or 0)
            elif item.service_id:
                total_services += float(item.total_amount or 0)
        
        self.total_products = total_products
        self.total_services = total_services
        self.total_amount = total_products + total_services


class WorkOrderItem(Base):
    __tablename__ = "work_order_items"
    
    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), nullable=False, index=True)
    
    # Relaciones opcionales (producto o servicio)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)
    
    # Detalles del item
    description = Column(String(500), nullable=False)
    code = Column(String(50), nullable=True)  # Código del producto/servicio
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    subtotal = Column(Numeric(12, 2), nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    work_order = relationship("WorkOrder", back_populates="items")
    product = relationship("Product")
    service = relationship("Service")
    warehouse = relationship("Warehouse")
    
    def __repr__(self):
        return f"<WorkOrderItem(id={self.id}, description='{self.description}', quantity={self.quantity})>"
    
    @property
    def item_type(self) -> str:
        """Tipo de item (producto o servicio)"""
        if self.product_id:
            return "product"
        elif self.service_id:
            return "service"
        return "other"
