from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Enum, ForeignKey, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class VehicleType(str, enum.Enum):
    SEDAN = "sedan"
    SUV = "suv"
    TRUCK = "truck"
    HATCHBACK = "hatchback"
    COUPE = "coupe"
    CONVERTIBLE = "convertible"
    VAN = "van"
    MOTORCYCLE = "motorcycle"
    OTHER = "other"


class FuelType(str, enum.Enum):
    GASOLINE = "gasoline"
    DIESEL = "diesel"
    ELECTRIC = "electric"
    HYBRID = "hybrid"
    CNG = "cng"  # Compressed Natural Gas
    LPG = "lpg"  # Liquefied Petroleum Gas
    OTHER = "other"


class TransmissionType(str, enum.Enum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"
    CVT = "cvt"  # Continuously Variable Transmission
    SEMI_AUTOMATIC = "semi_automatic"


class Vehicle(Base):
    __tablename__ = "vehicles"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    
    # Información básica del vehículo
    license_plate = Column(String(20), nullable=False, index=True)
    brand = Column(String(100), nullable=False)  # Marca / Marca comercial
    model = Column(String(100), nullable=False)
    manufacturing_year = Column(Integer, nullable=False)
    vehicle_type = Column(Enum(VehicleType), nullable=False)
    color = Column(String(50), nullable=True)
    fuel_type = Column(Enum(FuelType), nullable=False)
    engine_capacity = Column(Numeric(5, 2), nullable=True)  # Capacidad del motor en litros/cc
    transmission = Column(Enum(TransmissionType), nullable=False)
    
    # Metadatos
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    company = relationship("Company", back_populates="vehicles")
    client = relationship("Client", back_populates="vehicles")
    work_orders = relationship("WorkOrder", back_populates="vehicle")
    oil_change_reminders = relationship("OilChangeReminder", back_populates="vehicle")
    
    def __repr__(self):
        return f"<Vehicle(id={self.id}, license_plate='{self.license_plate}', brand='{self.brand}', model='{self.model}')>"
    
    @property
    def display_name(self) -> str:
        """Nombre para mostrar del vehículo"""
        return f"{self.brand} {self.model} - {self.license_plate}"
