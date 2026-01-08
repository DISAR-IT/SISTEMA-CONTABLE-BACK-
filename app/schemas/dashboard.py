from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


Direction = Literal["up", "down", "neutral"]


class SmartComparison(BaseModel):
    percentage: int = Field(..., description="Percentage change vs comparison period")
    direction: Direction
    message: str


class SmartKPI(BaseModel):
    current: float
    period: str
    comparison: SmartComparison


class DashboardOverview(BaseModel):
    sales: SmartKPI
    servicesCount: SmartKPI
    vehiclesServiced: SmartKPI


class SalesHistoryPoint(BaseModel):
    date: str
    amount: float
    orders: int


class TopServiceItem(BaseModel):
    id: str
    name: str
    count: int
    revenue: float
    color: Optional[str] = None


class VehicleTodayItem(BaseModel):
    id: str
    plate: str
    model: str
    service_time: str
    status: Literal["in_progress", "completed"]
    service_summary: str


class StockAlertItem(BaseModel):
    id: str
    name: str
    current_stock: float
    min_stock: float
    status: Literal["critical", "warning"]

