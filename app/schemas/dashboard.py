from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


Trend = Literal["up", "down", "stable"]
InvoiceStatus = Literal["paid", "pending", "overdue", "cancelled"]
AlertSeverity = Literal["low", "medium", "high"]


class DashboardMetric(BaseModel):
    current: float
    previous: float
    changePercentage: float
    trend: Trend


class DashboardOverview(BaseModel):
    totalRevenue: DashboardMetric
    accountsReceivable: DashboardMetric
    accountsPayable: DashboardMetric
    netProfit: DashboardMetric


class CashFlowItem(BaseModel):
    month: str
    income: float
    expenses: float


class RevenueByCategoryItem(BaseModel):
    category: str
    value: float


class RecentInvoiceItem(BaseModel):
    id: str
    customerName: str
    amount: float
    status: InvoiceStatus
    dueDate: str
    issueDate: str


class PendingAlertItem(BaseModel):
    id: str
    type: str
    message: str
    severity: AlertSeverity


class DashboardBillingSummaryResponse(BaseModel):
    overview: DashboardOverview
    cashFlow: List[CashFlowItem]
    revenueByCategory: List[RevenueByCategoryItem]
    recentInvoices: List[RecentInvoiceItem]
    pendingAlerts: List[PendingAlertItem]

