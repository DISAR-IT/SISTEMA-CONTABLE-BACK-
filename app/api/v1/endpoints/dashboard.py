from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Tuple

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, and_, extract
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_company_context, get_db, require_roles_or_permission
from app.models.user import User, UserRole
from app.models.invoice import Invoice, InvoiceStatus
from app.models.sales_note import SalesNote, SalesNoteStatus
from app.models.purchase import Purchase, PurchaseStatus
from app.models.receivables import AccountReceivable, AccountsReceivableStatus
from app.models.payables import AccountPayable, AccountsPayableStatus
from app.models.category import Category
from app.models.product import Product
from app.schemas.dashboard import (
    DashboardBillingSummaryResponse,
    DashboardOverview,
    DashboardMetric,
    CashFlowItem,
    RevenueByCategoryItem,
    RecentInvoiceItem,
    PendingAlertItem,
)

router = APIRouter()


def _to_float(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def _get_trend(current: float, previous: float) -> str:
    if current > previous:
        return "up"
    if current < previous:
        return "down"
    return "stable"


def _get_percentage_change(current: float, previous: float) -> float:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100, 1)


def _get_month_bounds(year: int, month: int) -> Tuple[date, date]:
    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])
    return first_day, last_day


@router.get("/billing-summary", response_model=DashboardBillingSummaryResponse)
async def get_dashboard_billing_summary(
    current_user: User = Depends(
        require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR, UserRole.VENDEDOR, UserRole.USUARIO])
    ),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db),
):
    today = date.today()
    current_month_first, current_month_last = _get_month_bounds(today.year, today.month)
    
    # Previous month bounds
    if today.month == 1:
        prev_month_year, prev_month_num = today.year - 1, 12
    else:
        prev_month_year, prev_month_num = today.year, today.month - 1
    prev_month_first, prev_month_last = _get_month_bounds(prev_month_year, prev_month_num)

    # 1. TOTAL REVENUE (Invoices + SalesNotes)
    async def get_revenue(start: date, end: date):
        inv_sum = await db.scalar(
            select(func.sum(Invoice.total_amount)).where(
                Invoice.company_id == company_id,
                Invoice.status != InvoiceStatus.CANCELLED,
                Invoice.issue_date.between(start, end)
            )
        )
        sn_sum = await db.scalar(
            select(func.sum(SalesNote.total_amount)).where(
                SalesNote.company_id == company_id,
                SalesNote.status != SalesNoteStatus.CANCELLED,
                SalesNote.issue_date.between(start, end)
            )
        )
        return _to_float(inv_sum) + _to_float(sn_sum)

    rev_current = await get_revenue(current_month_first, today)
    rev_previous = await get_revenue(prev_month_first, prev_month_last)

    # 2. ACCOUNTS RECEIVABLE
    async def get_receivables(at_date: date):
        # Outstanding balances for docs issued on or before at_date
        res = await db.scalar(
            select(func.sum(AccountReceivable.balance)).where(
                AccountReceivable.company_id == company_id,
                AccountReceivable.status != AccountsReceivableStatus.PAID,
                AccountReceivable.date_issue <= at_date
            )
        )
        return _to_float(res)

    ar_current = await get_receivables(today)
    ar_previous = await get_receivables(prev_month_last)

    # 3. ACCOUNTS PAYABLE
    async def get_payables(at_date: date):
        res = await db.scalar(
            select(func.sum(AccountPayable.balance)).where(
                AccountPayable.company_id == company_id,
                AccountPayable.status != AccountsPayableStatus.PAID,
                AccountPayable.date_issue <= at_date
            )
        )
        return _to_float(res)

    ap_current = await get_payables(today)
    ap_previous = await get_payables(prev_month_last)

    # 4. NET PROFIT (Revenue - Expenses)
    async def get_expenses(start: date, end: date):
        res = await db.scalar(
            select(func.sum(Purchase.total_amount)).where(
                Purchase.company_id == company_id,
                Purchase.status != PurchaseStatus.CANCELLED,
                Purchase.issue_date.between(start, end)
            )
        )
        return _to_float(res)

    expenses_current = await get_expenses(current_month_first, today)
    expenses_previous = await get_expenses(prev_month_first, prev_month_last)
    
    profit_current = rev_current - expenses_current
    profit_previous = rev_previous - expenses_previous

    # Overview Metrics object
    overview = DashboardOverview(
        totalRevenue=DashboardMetric(
            current=rev_current,
            previous=rev_previous,
            changePercentage=_get_percentage_change(rev_current, rev_previous),
            trend=_get_trend(rev_current, rev_previous)
        ),
        accountsReceivable=DashboardMetric(
            current=ar_current,
            previous=ar_previous,
            changePercentage=_get_percentage_change(ar_current, ar_previous),
            trend=_get_trend(ar_current, ar_previous)
        ),
        accountsPayable=DashboardMetric(
            current=ap_current,
            previous=ap_previous,
            changePercentage=_get_percentage_change(ap_current, ap_previous),
            trend=_get_trend(ap_current, ap_previous)
        ),
        netProfit=DashboardMetric(
            current=profit_current,
            previous=profit_previous,
            changePercentage=_get_percentage_change(profit_current, profit_previous),
            trend=_get_trend(profit_current, profit_previous)
        )
    )

    # 5. CASH FLOW (Last 7 months)
    cash_flow = []
    for i in range(6, -1, -1):
        target_date = today - timedelta(days=i * 30)
        target_start, target_end = _get_month_bounds(target_date.year, target_date.month)
        
        income = await get_revenue(target_start, target_end)
        expenses = await get_expenses(target_start, target_end)
        
        cash_flow.append(CashFlowItem(
            month=target_start.strftime("%b"),
            income=income,
            expenses=expenses
        ))

    # 6. REVENUE BY CATEGORY
    revenue_by_cat = []
    cat_revenue_query = (
        select(Category.name, func.sum(Invoice.total_amount))
        .join(Invoice, Invoice.category_id == Category.id)
        .where(Invoice.company_id == company_id, Invoice.status != InvoiceStatus.CANCELLED)
        .group_by(Category.name)
    )
    cat_rev_rows = (await db.execute(cat_revenue_query)).all()
    for name, total in cat_rev_rows:
        revenue_by_cat.append(RevenueByCategoryItem(category=name, value=_to_float(total)))

    # 7. RECENT INVOICES
    recent_invoices = []
    recent_inv_query = (
        select(Invoice)
        .options(selectinload(Invoice.client))
        .where(Invoice.company_id == company_id)
        .order_by(Invoice.issue_date.desc(), Invoice.created_at.desc())
        .limit(5)
    )
    recent_inv_rows = (await db.execute(recent_inv_query)).scalars().all()
    for inv in recent_inv_rows:
        # Map DB status to spec status
        status_map = {
            InvoiceStatus.PAID: "paid",
            InvoiceStatus.OVERDUE: "overdue",
            InvoiceStatus.CANCELLED: "cancelled",
        }
        spec_status = status_map.get(inv.status, "pending")
        if inv.is_overdue and spec_status != "cancelled":
            spec_status = "overdue"

        recent_invoices.append(RecentInvoiceItem(
            id=inv.invoice_number,
            customerName=inv.client.full_name if inv.client else "Unknown",
            amount=_to_float(inv.total_amount),
            status=spec_status,
            dueDate=inv.due_date.isoformat(),
            issueDate=inv.issue_date.isoformat()
        ))

    # 8. PENDING ALERTS
    alerts = []
    
    # Overdue Invoices alert
    overdue_count = await db.scalar(
        select(func.count(Invoice.id)).where(
            Invoice.company_id == company_id,
            Invoice.status != InvoiceStatus.CANCELLED,
            Invoice.status != InvoiceStatus.PAID,
            Invoice.due_date < today
        )
    )
    if overdue_count > 0:
        alerts.append(PendingAlertItem(
            id="AL-001",
            type="overdue_invoices",
            message=f"You have {overdue_count} overdue invoices",
            severity="high"
        ))

    # Stock Alert
    low_stock_count = await db.scalar(
        select(func.count(Product.id)).where(
            Product.company_id == company_id,
            Product.is_active.is_(True),
            Product.stock_quantity <= Product.min_stock,
            Product.min_stock > 0
        )
    )
    if low_stock_count > 0:
        alerts.append(PendingAlertItem(
            id="AL-002",
            type="low_stock",
            message=f"{low_stock_count} products are low on stock",
            severity="medium"
        ))

    return DashboardBillingSummaryResponse(
        overview=overview,
        cashFlow=cash_flow,
        revenueByCategory=revenue_by_cat,
        recentInvoices=recent_invoices,
        pendingAlerts=alerts
    )

