# Dashboard API Documentation

This document provides technical details for the refactored Dashboard API.

## Endpoint: `/api/v1/dashboard/billing-summary`

Provides a comprehensive summary of billing, accounting, and operational metrics for the dashboard.

### Request Information

- **Method**: `GET`
- **Authentication**: Required (Standard Auth Bearer Token)
- **Headers**:
  - `X-Company-ID`: The ID of the company context (Required).
  - `X-Emission-Point-ID`: (Optional) Filter by specific emission point.

### Response JSON Structure

```json
{
  "overview": {
    "totalRevenue": {
      "current": 125000.5,
      "previous": 110000.0,
      "changePercentage": 13.6,
      "trend": "up"
    },
    "accountsReceivable": {
      "current": 45000.0,
      "previous": 48000.0,
      "changePercentage": -6.2,
      "trend": "down"
    },
    "accountsPayable": {
      "current": 12000.0,
      "previous": 10000.0,
      "changePercentage": 20.0,
      "trend": "up"
    },
    "netProfit": {
      "current": 68000.5,
      "previous": 52000.0,
      "changePercentage": 30.8,
      "trend": "up"
    }
  },
  "cashFlow": [
    { "month": "Jan", "income": 4000, "expenses": 2400 },
    { "month": "Feb", "income": 3000, "expenses": 1398 },
    { "month": "Mar", "income": 2000, "expenses": 9800 },
    { "month": "Apr", "income": 2780, "expenses": 3908 },
    { "month": "May", "income": 1890, "expenses": 4800 },
    { "month": "Jun", "income": 2390, "expenses": 3800 },
    { "month": "Jul", "income": 3490, "expenses": 4300 }
  ],
  "revenueByCategory": [
    { "category": "Services", "value": 45000 },
    { "category": "Products", "value": 35000 },
    { "category": "Maintenance", "value": 25000 }
  ],
  "recentInvoices": [
    {
      "id": "INV-001",
      "customerName": "John Doe",
      "amount": 1200.0,
      "status": "paid",
      "dueDate": "2024-03-20",
      "issueDate": "2024-03-10"
    }
  ],
  "pendingAlerts": [
    {
      "id": "AL-001",
      "type": "overdue_invoices",
      "message": "You have 5 overdue invoices",
      "severity": "high"
    },
    {
      "id": "AL-002",
      "type": "low_stock",
      "message": "3 products are low on stock",
      "severity": "medium"
    }
  ]
}
```

### Property Definitions

#### Overview Metrics (`totalRevenue`, `accountsReceivable`, `accountsPayable`, `netProfit`)

- `current`: Value for the current month (or active period).
- `previous`: Value for the previous month (for comparison).
- `changePercentage`: Statistical difference between current and previous.
- `trend`: "up", "down", or "stable".

#### Items

- **CashFlow**: Monthly aggregation of income (Revenue) and expenses (Purchases).
- **RevenueByCategory**: Sum of revenue grouped by the category linked to invoices and sales notes.
- **RecentInvoices**: The 5 most recent invoices issued.
  - `status`: "paid", "pending", "overdue", "cancelled".
- **PendingAlerts**: System-generated notifications.
  - `type`: "overdue_invoices", "low_stock", "tax_deadline", etc.
  - `severity`: "low", "medium", "high".

### Implementation Example (Fetch API)

```javascript
fetch("http://your-api-url/api/v1/dashboard/billing-summary", {
  headers: {
    Authorization: "Bearer YOUR_TOKEN",
    "X-Company-ID": "1",
  },
})
  .then((response) => response.json())
  .then((data) => console.log(data));
```
