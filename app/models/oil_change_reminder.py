from sqlalchemy import Column, Integer, String, Numeric, Boolean, DateTime, Text, Enum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from typing import Optional
from app.core.database import Base


class ReminderStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    OVERDUE = "overdue"


class OilChangeReminder(Base):
    __tablename__ = "oil_change_reminders"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), nullable=True, index=True)
    
    # Fechas
    reminder_date = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # Kilometraje
    mileage_at_service = Column(Numeric(10, 2), nullable=True)  # Kilometraje cuando se hizo el cambio
    estimated_next_mileage = Column(Numeric(10, 2), nullable=True)  # Kilometraje estimado para próximo cambio
    oil_change_mileage_interval = Column(Numeric(10, 2), default=5000, nullable=False)  # Intervalo en km (default 5000)
    
    # Estado
    is_notified = Column(Boolean, default=False, nullable=False)
    status = Column(Enum(ReminderStatus), default=ReminderStatus.PENDING, nullable=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="oil_change_reminders")
    vehicle = relationship("Vehicle", back_populates="oil_change_reminders")
    work_order = relationship("WorkOrder", foreign_keys=[work_order_id])
    
    def __repr__(self):
        return f"<OilChangeReminder(id={self.id}, vehicle_id={self.vehicle_id}, status='{self.status}')>"
    
    def update_status(self, current_mileage: Optional[float] = None):
        """Update reminder status based on current date and mileage"""
        from datetime import datetime, timezone
        
        now = datetime.now(timezone.utc)
        
        # Check if overdue by date
        if self.reminder_date < now:
            if self.status == ReminderStatus.PENDING:
                self.status = ReminderStatus.OVERDUE
        elif self.status == ReminderStatus.OVERDUE:
            # If date is in future but was overdue, keep as overdue until completed
            pass
        
        # Check if overdue by mileage (if current_mileage provided)
        if current_mileage and self.estimated_next_mileage:
            if current_mileage >= float(self.estimated_next_mileage):
                if self.status == ReminderStatus.PENDING:
                    self.status = ReminderStatus.OVERDUE
