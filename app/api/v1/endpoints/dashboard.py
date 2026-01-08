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
from app.models.work_order import WorkOrder, WorkOrderItem, WorkOrderStatus
from app.models.service import Service
from app.schemas.dashboard import (
    DashboardOverview,
    SalesHistoryPoint,
    StockAlertItem,
    TopServiceItem,
    VehicleTodayItem,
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


def _sales_statuses():
    # Consideramos “venta” cuando el trabajo ya fue completado o facturado.
    return (WorkOrderStatus.COMPLETED, WorkOrderStatus.BILLED)


@router.get("/overview", response_model=DashboardOverview)
async def dashboard_overview(
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR, UserRole.CONTADOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc).date()
    today_start, today_end = _day_bounds_utc(now)
    yday_start, yday_end = _day_bounds_utc(now - timedelta(days=1))

    base_filters = [WorkOrder.company_id == company_id, WorkOrder.status.in_(_sales_statuses())]
    if emission_point_id:
        base_filters.append(WorkOrder.point_emission_id == emission_point_id)

    # Sales (sum of work orders total_amount)
    sales_today = _to_float(
        (
            await db.execute(
                select(func.coalesce(func.sum(WorkOrder.total_amount), 0)).where(
                    *base_filters, WorkOrder.start_time >= today_start, WorkOrder.start_time < today_end
                )
            )
        ).scalar_one()
    )
    sales_yday = _to_float(
        (
            await db.execute(
                select(func.coalesce(func.sum(WorkOrder.total_amount), 0)).where(
                    *base_filters, WorkOrder.start_time >= yday_start, WorkOrder.start_time < yday_end
                )
            )
        ).scalar_one()
    )

    # Services count (sum of service item quantities)
    services_today = _to_float(
        (
            await db.execute(
                select(func.coalesce(func.sum(WorkOrderItem.quantity), 0))
                .join(WorkOrder, WorkOrder.id == WorkOrderItem.work_order_id)
                .where(
                    WorkOrder.company_id == company_id,
                    WorkOrder.status.in_(_sales_statuses()),
                    WorkOrder.start_time >= today_start,
                    WorkOrder.start_time < today_end,
                    WorkOrderItem.service_id.is_not(None),
                    *( [WorkOrder.point_emission_id == emission_point_id] if emission_point_id else [] ),
                )
            )
        ).scalar_one()
    )
    services_yday = _to_float(
        (
            await db.execute(
                select(func.coalesce(func.sum(WorkOrderItem.quantity), 0))
                .join(WorkOrder, WorkOrder.id == WorkOrderItem.work_order_id)
                .where(
                    WorkOrder.company_id == company_id,
                    WorkOrder.status.in_(_sales_statuses()),
                    WorkOrder.start_time >= yday_start,
                    WorkOrder.start_time < yday_end,
                    WorkOrderItem.service_id.is_not(None),
                    *( [WorkOrder.point_emission_id == emission_point_id] if emission_point_id else [] ),
                )
            )
        ).scalar_one()
    )

    # Vehicles serviced (distinct vehicles)
    vehicles_today = int(
        (
            await db.execute(
                select(func.count(func.distinct(WorkOrder.vehicle_id))).where(
                    *base_filters, WorkOrder.start_time >= today_start, WorkOrder.start_time < today_end
                )
            )
        ).scalar_one()
        or 0
    )
    vehicles_yday = int(
        (
            await db.execute(
                select(func.count(func.distinct(WorkOrder.vehicle_id))).where(
                    *base_filters, WorkOrder.start_time >= yday_start, WorkOrder.start_time < yday_end
                )
            )
        ).scalar_one()
        or 0
    )

    sales_kpi = _make_kpi(
        current=sales_today,
        previous=sales_yday,
        period="today",
        message=(
            "You sold 18% more than yesterday"
            if sales_today > sales_yday
            else ("You sold less than yesterday" if sales_today < sales_yday else "Same as yesterday")
        ),
    )

    delta_services = int(round(services_today - services_yday))
    services_kpi = _make_kpi(
        current=services_today,
        previous=services_yday,
        period="today",
        message=(
            f"{abs(delta_services)} more services than yesterday"
            if delta_services > 0
            else (f"{abs(delta_services)} fewer services than yesterday" if delta_services < 0 else "Same as yesterday")
        ),
    )

    delta_vehicles = vehicles_today - vehicles_yday
    vehicles_kpi = _make_kpi(
        current=float(vehicles_today),
        previous=float(vehicles_yday),
        period="today",
        message=(
            f"{abs(delta_vehicles)} more vehicles than yesterday"
            if delta_vehicles > 0
            else (
                f"{abs(delta_vehicles)} fewer vehicles than yesterday"
                if delta_vehicles < 0
                else "Same as yesterday"
            )
        ),
    )

    return DashboardOverview(
        sales=sales_kpi,
        servicesCount=services_kpi,
        vehiclesServiced=vehicles_kpi,
    )


@router.get("/sales-history", response_model=List[SalesHistoryPoint])
async def dashboard_sales_history(
    days: int = Query(30, ge=1, le=365, description="How many days back (daily view)"),
    view: str = Query("daily", pattern="^(daily|monthly)$", description="Chart granularity"),
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR, UserRole.CONTADOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    # Nota: devolvemos date como string ISO.
    today = datetime.now(timezone.utc).date()

    if view == "monthly":
        # Para monthly, devolvemos los últimos N días agregados por mes, con date=YYYY-MM-01
        start = today - timedelta(days=days - 1)
    else:
        start = today - timedelta(days=days - 1)

    start_dt, _ = _day_bounds_utc(start)
    _, end_dt = _day_bounds_utc(today + timedelta(days=1))  # hasta mañana (exclusivo)

    filters = [WorkOrder.company_id == company_id, WorkOrder.status.in_(_sales_statuses())]
    if emission_point_id:
        filters.append(WorkOrder.point_emission_id == emission_point_id)

    dialect = None
    try:
        if db.bind is not None and db.bind.dialect is not None:
            dialect = db.bind.dialect.name
    except Exception:
        dialect = None

    if view == "monthly":
        if dialect == "sqlite":
            bucket = func.strftime("%Y-%m-01", WorkOrder.start_time)
        else:
            bucket = func.date_trunc("month", WorkOrder.start_time)
    else:
        if dialect == "sqlite":
            bucket = func.strftime("%Y-%m-%d", WorkOrder.start_time)
        else:
            bucket = func.date(WorkOrder.start_time)

    rows = (
        await db.execute(
            select(
                bucket.label("bucket"),
                func.coalesce(func.sum(WorkOrder.total_amount), 0).label("amount"),
                func.count(WorkOrder.id).label("orders"),
            )
            .where(*filters, WorkOrder.start_time >= start_dt, WorkOrder.start_time < end_dt)
            .group_by(bucket)
            .order_by(bucket)
        )
    ).all()

    # Normalizar key a string
    agg: Dict[str, Tuple[float, int]] = {}
    for b, amount, orders in rows:
        if isinstance(b, (datetime, date)):
            key = b.date().isoformat() if isinstance(b, datetime) else b.isoformat()
        else:
            key = str(b)
            # date_trunc(month) en Postgres devuelve datetime; date_trunc(day) no lo usamos aquí.
            if len(key) == 7:  # "YYYY-MM"
                key = f"{key}-01"
        agg[key] = (_to_float(amount), int(orders or 0))

    if view == "monthly":
        # Construir lista de meses presentes entre start y today.
        def first_of_month(d: date) -> date:
            return date(d.year, d.month, 1)

        cursor = first_of_month(start)
        end_month = first_of_month(today)
        out: List[SalesHistoryPoint] = []
        while cursor <= end_month:
            key = cursor.isoformat()
            amount, orders = agg.get(key, (0.0, 0))
            out.append(SalesHistoryPoint(date=key, amount=round(amount, 2), orders=orders))
            # avanzar un mes
            if cursor.month == 12:
                cursor = date(cursor.year + 1, 1, 1)
            else:
                cursor = date(cursor.year, cursor.month + 1, 1)
        return out

    # daily: devolver todos los días (incluye ceros)
    out = []
    cursor = start
    while cursor <= today:
        key = cursor.isoformat()
        amount, orders = agg.get(key, (0.0, 0))
        out.append(SalesHistoryPoint(date=key, amount=round(amount, 2), orders=orders))
        cursor = cursor + timedelta(days=1)
    return out


@router.get("/top-services", response_model=List[TopServiceItem])
async def dashboard_top_services(
    days: int = Query(30, ge=1, le=365, description="How many days back"),
    limit: int = Query(5, ge=1, le=50, description="Top N services"),
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR, UserRole.CONTADOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    start_dt, _ = _day_bounds_utc(start)
    _, end_dt = _day_bounds_utc(today + timedelta(days=1))

    filters = [
        WorkOrder.company_id == company_id,
        WorkOrder.status.in_(_sales_statuses()),
        WorkOrder.start_time >= start_dt,
        WorkOrder.start_time < end_dt,
    ]
    if emission_point_id:
        filters.append(WorkOrder.point_emission_id == emission_point_id)

    rows = (
        await db.execute(
            select(
                Service.id,
                Service.name,
                func.coalesce(func.sum(WorkOrderItem.quantity), 0).label("qty"),
                func.coalesce(func.sum(WorkOrderItem.total_amount), 0).label("revenue"),
            )
            .join(WorkOrderItem, WorkOrderItem.service_id == Service.id)
            .join(WorkOrder, WorkOrder.id == WorkOrderItem.work_order_id)
            .where(*filters, Service.company_id == company_id)
            .group_by(Service.id, Service.name)
            .order_by(func.sum(WorkOrderItem.total_amount).desc())
            .limit(limit)
        )
    ).all()

    out: List[TopServiceItem] = []
    for sid, name, qty, revenue in rows:
        out.append(
            TopServiceItem(
                id=f"srv_{sid}",
                name=name,
                count=int(round(_to_float(qty))),
                revenue=round(_to_float(revenue), 2),
                color=_stable_color_from_int(int(sid)),
            )
        )
    return out


@router.get("/vehicles-today", response_model=List[VehicleTodayItem])
async def dashboard_vehicles_today(
    limit: int = Query(50, ge=1, le=200, description="Max vehicles to return"),
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.VENDEDOR, UserRole.CONTADOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    start_dt, end_dt = _day_bounds_utc(today)

    filters = [WorkOrder.company_id == company_id, WorkOrder.start_time >= start_dt, WorkOrder.start_time < end_dt]
    if emission_point_id:
        filters.append(WorkOrder.point_emission_id == emission_point_id)

    result = await db.execute(
        select(WorkOrder)
        .options(
            selectinload(WorkOrder.vehicle),
            selectinload(WorkOrder.items).selectinload(WorkOrderItem.service),
        )
        .where(*filters)
        .order_by(WorkOrder.start_time.asc())
        .limit(limit)
    )
    orders = result.scalars().all()

    out: List[VehicleTodayItem] = []
    for wo in orders:
        plate = wo.vehicle.license_plate if wo.vehicle else ""
        model = ""
        if wo.vehicle:
            model = f"{wo.vehicle.brand} {wo.vehicle.model}".strip()

        service_names: List[str] = []
        if wo.items:
            for it in wo.items:
                if it.service_id and it.service and it.service.name:
                    if it.service.name not in service_names:
                        service_names.append(it.service.name)

        service_summary = ", ".join(service_names[:3]) if service_names else "Service"

        status = "in_progress" if wo.status == WorkOrderStatus.IN_PROGRESS else "completed"
        service_time = wo.start_time.astimezone(timezone.utc).strftime("%I:%M %p").lstrip("0")

        out.append(
            VehicleTodayItem(
                id=f"veh_{wo.vehicle_id}",
                plate=plate,
                model=model,
                service_time=service_time,
                status=status,
                service_summary=service_summary,
            )
        )
    return out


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

