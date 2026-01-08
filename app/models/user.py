from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
from app.core.database import Base


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    VENDEDOR = "VENDEDOR"
    CONTADOR = "CONTADOR"
    USUARIO = "USUARIO"


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    email = Column(String, index=True, nullable=False)  # Ya no es único globalmente
    username = Column(String, index=True, nullable=False)  # Ya no es único globalmente
    full_name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(ENUM(UserRole, name="userrole"), default=UserRole.USUARIO, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True))
    
    # Relaciones
    company = relationship("Company", back_populates="users")
    user_companies = relationship("UserCompany", back_populates="user", cascade="all, delete-orphan")
    invoices_created = relationship("Invoice", back_populates="created_by_user")
    sales_notes_created = relationship("SalesNote", back_populates="created_by_user")
    purchase_settlements_created = relationship("PurchaseSettlement", back_populates="created_by_user")
    purchases_created = relationship("Purchase", back_populates="created_by_user")
    transits_created = relationship("Transit", back_populates="created_by_user")
    work_orders = relationship("WorkOrder", foreign_keys="[WorkOrder.technician_id]")
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
    
    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN
    
    @property
    def is_vendedor(self) -> bool:
        return self.role == UserRole.VENDEDOR
    
    @property
    def is_contador(self) -> bool:
        return self.role == UserRole.CONTADOR


class UserCompany(Base):
    __tablename__ = "user_companies"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    # Rol opcional específico por empresa (si aplica políticas distintas por empresa)
    role = Column(ENUM(UserRole, name="userrole"), nullable=True)

    user = relationship("User", back_populates="user_companies")
    company = relationship("Company", back_populates="user_companies")
