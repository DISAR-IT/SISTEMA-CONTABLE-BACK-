from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint, BigInteger, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Establishment(Base):
    __tablename__ = "establishments"
    __table_args__ = (
        UniqueConstraint('company_id', 'code', name='uq_establishments_company_code'),
    )

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)

    point_emission = Column(String(20), nullable=False)
    code = Column(String(20), nullable=False)
    address = Column(String(255), nullable=False)

    # Secuenciales iniciales por tipo de comprobante
    invoice_seq = Column(BigInteger, default=0, nullable=False)
    credit_note_seq = Column(BigInteger, default=0, nullable=False)
    debit_note_seq = Column(BigInteger, default=0, nullable=False)
    retention_seq = Column(BigInteger, default=0, nullable=False)
    purchase_liq_seq = Column(BigInteger, default=0, nullable=False)
    shipping_guide_seq = Column(BigInteger, default=0, nullable=False)

    # Información para identificar el punto de emisión
    info = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    company = relationship("Company")
