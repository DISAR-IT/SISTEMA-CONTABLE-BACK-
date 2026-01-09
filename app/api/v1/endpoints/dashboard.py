from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_company_context, get_db, get_optional_establishment_context, require_roles_or_permission
from app.models.product import Product
from app.models.product_stock import ProductStock
from app.models.user import User, UserRole
from app.models.service import Service
from app.schemas.dashboard import (
    DashboardOverview,
    StockAlertItem,
    SmartComparison,
    SmartKPI,
)


router = APIRouter()


def _to_float(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def _direction(current: float, previous: float) -> str:
    if current > previous:
        return "up"
    if current < previous:
        return "down"
    return "neutral"


def _percentage_change(current: float, previous: float) -> int:
    if previous == 0:
        return 100 if current > 0 else 0
    return int(round(((current - previous) / previous) * 100))


def _make_kpi(
    *,
    current: float,
    previous: float,
    period: str,
    message: str,
) -> SmartKPI:
    return SmartKPI(
        current=float(round(current, 2)),
        period=period,
        comparison=SmartComparison(
            percentage=_percentage_change(current, previous),
            direction=_direction(current, previous),
            message=message,
        ),
    )


def _day_bounds_utc(d: date) -> Tuple[datetime, datetime]:
    start = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return start, end


def _stable_color_from_int(n: int) -> str:
    # Determinístico y suficientemente variado para charts.
    x = (n * 2654435761) & 0xFFFFFFFF
    r = (x >> 16) & 0xFF
    g = (x >> 8) & 0xFF
    b = x & 0xFF
    # Evitar colores demasiado oscuros
    r = max(r, 80)
    g = max(g, 80)
    b = max(b, 80)
    return f"#{r:02X}{g:02X}{b:02X}"


@router.get("/stock-alerts", response_model=List[StockAlertItem])
async def dashboard_stock_alerts(
    limit: int = Query(20, ge=1, le=200, description="Max stock alerts to return"),
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR, UserRole.CONTADOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    # Sum stock across warehouses; if no per-warehouse rows exist, fallback to Product.stock_quantity.
    rows = (
        await db.execute(
            select(
                Product.id,
                Product.name,
                Product.min_stock,
                Product.stock_quantity,
                func.sum(ProductStock.quantity).label("sum_stock"),
                func.count(ProductStock.id).label("stock_rows"),
            )
            .outerjoin(ProductStock, ProductStock.product_id == Product.id)
            .where(Product.company_id == company_id, Product.is_active.is_(True))
            .group_by(Product.id, Product.name, Product.min_stock, Product.stock_quantity)
        )
    ).all()

    alerts: List[StockAlertItem] = []
    for pid, name, min_stock, stock_quantity, sum_stock, stock_rows in rows:
        min_s = _to_float(min_stock)
        if min_s <= 0:
            continue
        current = _to_float(sum_stock) if int(stock_rows or 0) > 0 else float(stock_quantity or 0)

        if current > min_s:
            continue

        status = "critical" if (current <= 0 or current <= (min_s * 0.5)) else "warning"
        alerts.append(
            StockAlertItem(
                id=f"prod_{pid}",
                name=name,
                current_stock=round(current, 2),
                min_stock=round(min_s, 2),
                status=status,
            )
        )

    # Ordenar por severidad y por menor stock relativo
    def sort_key(a: StockAlertItem):
        sev = 0 if a.status == "critical" else 1
        ratio = (a.current_stock / a.min_stock) if a.min_stock else 0
        return (sev, ratio, a.current_stock)

    alerts.sort(key=sort_key)
    return alerts[:limit]

