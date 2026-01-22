from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema, TimestampMixin, IDMixin, ListResponse
from app.models.receivables import AccountsReceivableStatus


class AccountReceivableBase(BaseModel):
    point_emission_id: Optional[int] = None
    client_id: int
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    date_issue: date
    date_due: date
    total_amount: Decimal = Field(..., ge=0)
    balance: Decimal = Field(..., ge=0)
    status: Optional[AccountsReceivableStatus] = AccountsReceivableStatus.PENDING
    currency: Optional[str] = Field("USD", min_length=3, max_length=3)


class AccountReceivableCreate(AccountReceivableBase):
    pass


class AccountReceivableUpdate(BaseModel):
    date_due: Optional[date] = None
    status: Optional[AccountsReceivableStatus] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=3)


class AccountReceivableResponse(AccountReceivableBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    journal_id: Optional[int] = None
    # Campos enriquecidos opcionales
    client: Optional[dict] = None
    invoice: Optional[dict] = None
    sales_note: Optional[dict] = None
    journal: Optional[dict] = None
    payment_receipt_description: Optional[str] = Field(None, description="Descripción del payment_receipt asociado")


class ReceivableInstallmentPatch(BaseModel):
    id: int = Field(..., description="ID de la cuota (CxC)")
    date_due: date
    amount: Decimal = Field(..., gt=0)


class ReceivableScheduleUpdate(BaseModel):
    installments: List[ReceivableInstallmentPatch] = Field(..., min_items=1)


class ClientAccountStatementResponse(BaseSchema):
    """Respuesta agrupada por factura para estado de cuenta del cliente"""
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    date_issue: date
    date_due: Optional[date] = None  # Fecha de vencimiento de la próxima cuota pendiente
    total_amount: Decimal = Field(..., ge=0)  # Suma total de todas las cuotas de la factura
    total_balance: Decimal = Field(..., ge=0)  # Suma del balance pendiente de todas las cuotas (saldo restante)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    total_installments: int = Field(..., ge=1, description="Número total de cuotas de la factura")
    pending_installments: int = Field(..., ge=0, description="Número de cuotas pendientes de pago")
    paid_installments: int = Field(..., ge=0, description="Número de cuotas cobradas")
    overdue_installments: int = Field(..., ge=0, description="Número de cuotas vencidas")
    days_overdue: Optional[int] = Field(None, description="Días vencidos de la última cuota vencida")
    paid_amount: Decimal = Field(..., ge=0, description="Valor pagado hasta ahora")
    # Campos enriquecidos
    client: Optional[dict] = None
    invoice: Optional[dict] = None
    sales_note: Optional[dict] = None


class GroupedReceivableInstallment(BaseModel):
    """Detalle de una cuota individual para la respuesta agrupada"""
    id: int
    date_due: date
    total_amount: Decimal
    balance: Decimal
    status: AccountsReceivableStatus



class GroupedReceivableResponse(BaseSchema):
    """Respuesta agrupada por factura, nota de venta o individual"""
    invoice_id: Optional[int] = None
    sales_note_id: Optional[int] = None
    receivable_id: Optional[int] = None  # Para casos individuales
    date_issue: date
    date_due: Optional[date] = None
    total_amount: Decimal = Field(..., ge=0)
    total_balance: Decimal = Field(..., ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    total_installments: int = Field(..., ge=1)
    paid_installments: int = Field(..., ge=0)
    pending_installments: int = Field(..., ge=0)
    installment_progress: str = Field(..., description="Progreso de cuotas (ej: 1/4)")
    type: str = Field(..., description="Tipo: INVOICE, SALES_NOTE, MANUAL")
    
    # Campos enriquecidos
    client: Optional[dict] = None
    invoice: Optional[dict] = None
    sales_note: Optional[dict] = None
    installments: List[GroupedReceivableInstallment] = Field(default_factory=list, description="Lista detallada de cuotas")


class ReceivablesReportItem(BaseModel):
    client_id: int
    identification: str
    client_name: str
    document_id: int
    document_type: str  # FAC or NV
    document_number: str
    credit_number: Optional[int] = None
    date_issue: date
    date_due: date
    total_amount: Decimal
    credit_number: Optional[int] = None
    installments_count: int
    paid_amount: Decimal
    remaining_balance: Decimal
    collected_installments: int
    overdue_installments: int
    overdue_days: int
    client_mobile: Optional[str] = None
    client_email: Optional[str] = None
    vendor_id: Optional[int] = None
    vendor_name: Optional[str] = None
    installment_value: Decimal


class ReceivablesReportSearch(BaseModel):
    search: Optional[str] = Field(None, description="Búsqueda por nombre de cliente o número de documento")
    client_id: Optional[int] = None
    vendor_id: Optional[int] = None
    issue_date_from: Optional[date] = None
    issue_date_to: Optional[date] = None
    only_with_balance: bool = False
    sort_by: Optional[str] = Field(None, description="Campo por el cual ordenar")
    sort_order: Optional[str] = Field("asc", description="Orden (asc o desc)")


class ReceivablesReportResponse(ListResponse[ReceivablesReportItem]):
    pass
