from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True)
    point_emission_id = Column(Integer, ForeignKey("establishments.id"), nullable=True)
    user_id = Column(Integer, nullable=True)  # opcional, se llenará desde session.info
    action = Column(String(50), nullable=False)  # CREATE, UPDATE, DELETE
    table_name = Column(String(100), nullable=False, index=True)
    record_id = Column(String, nullable=False)  # ID del registro afectado (puede ser Integer o String)
    old_values = Column(JSON)  # valores antes del cambio
    new_values = Column(JSON)  # valores después del cambio
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    def __repr__(self):
        return f"<AuditLog(id={self.id}, action='{self.action}', table='{self.table_name}', record_id='{self.record_id}')>"

