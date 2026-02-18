# Supplier Groups — Feature Documentation

## Overview

The **Supplier Groups** feature allows companies to classify their suppliers into named groups. Each group can optionally reference three accounting accounts:

| Account field      | Purpose                                         |
| ------------------ | ----------------------------------------------- |
| `account`          | General accounting account for the group        |
| `advance_account`  | Records supplier advance payments (prepayments) |
| `discount_account` | Records discounts received from the supplier    |

Suppliers can optionally be assigned to a group via the `group_id` field.

---

## Database Changes

Run the migration script once to apply the schema changes:

```bash
python add_supplier_groups.py
```

### New table: `supplier_groups`

| Column                | Type         | Required | Description                        |
| --------------------- | ------------ | -------- | ---------------------------------- |
| `id`                  | integer      | ✓        | Primary key                        |
| `company_id`          | integer      | ✓        | FK → companies                     |
| `code`                | varchar(50)  | ✓        | Unique code within the company     |
| `name`                | varchar(255) | ✓        | Group display name                 |
| `description`         | text         | —        | Optional description               |
| `account_id`          | integer      | —        | FK → accounts (general account)    |
| `advance_account_id`  | integer      | —        | FK → accounts (advance/prepayment) |
| `discount_account_id` | integer      | —        | FK → accounts (discount)           |
| `is_active`           | boolean      | ✓        | Default `true`                     |
| `created_at`          | timestamptz  | ✓        | Auto-set                           |
| `updated_at`          | timestamptz  | —        | Auto-updated                       |

### Modified table: `suppliers`

| Column     | Change                                  |
| ---------- | --------------------------------------- |
| `group_id` | New optional FK → `supplier_groups(id)` |

---

## API Reference

All endpoints require authentication (`Authorization: Bearer <token>`).  
Base path: `/api/v1/suppliers`

---

### Supplier Group Endpoints

#### `GET /suppliers/groups/`

List all supplier groups for the authenticated company.

**Query parameters**

| Param       | Type | Default | Description             |
| ----------- | ---- | ------- | ----------------------- |
| `page`      | int  | 1       | Page number             |
| `size`      | int  | 50      | Page size (max 200)     |
| `is_active` | bool | —       | Filter by active status |

**Response** `200 OK`

```json
{
  "data": [
    {
      "id": 1,
      "company_id": 5,
      "code": "GRP01",
      "name": "Main Suppliers",
      "description": "Primary product suppliers",
      "is_active": true,
      "account_id": 10,
      "account_code": "2.1.01.001",
      "account_name": "Cuentas por pagar proveedores",
      "advance_account_id": 12,
      "advance_account_code": "1.1.05.001",
      "advance_account_name": "Anticipos a proveedores",
      "discount_account_id": 15,
      "discount_account_code": "5.1.03.001",
      "discount_account_name": "Descuentos en compras",
      "created_at": "2026-02-17T22:00:00Z",
      "updated_at": null
    }
  ],
  "total": 1,
  "page": 1,
  "size": 50,
  "pages": 1
}
```

---

#### `GET /suppliers/groups/{group_id}`

Get a single supplier group by ID.

**Response** `200 OK` — same shape as a single item above.  
**Response** `404 Not Found` — group does not exist or belongs to another company.

---

#### `POST /suppliers/groups/`

Create a new supplier group.

**Request body**

```json
{
  "code": "GRP01",
  "name": "Main Suppliers",
  "description": "Optional description",
  "account_id": 10,
  "advance_account_id": 12,
  "discount_account_id": 15,
  "is_active": true
}
```

| Field                 | Required | Notes                             |
| --------------------- | -------- | --------------------------------- |
| `code`                | ✓        | Must be unique within the company |
| `name`                | ✓        |                                   |
| `description`         | —        |                                   |
| `account_id`          | —        | Must be a valid account ID        |
| `advance_account_id`  | —        | Must be a valid account ID        |
| `discount_account_id` | —        | Must be a valid account ID        |
| `is_active`           | —        | Defaults to `true`                |

**Response** `201 Created`  
**Response** `409 Conflict` — code already exists in the company.

---

#### `PUT /suppliers/groups/{group_id}`

Update an existing supplier group. All fields are optional (partial update).

**Request body** — same fields as `POST`, all optional.

**Response** `200 OK`  
**Response** `404 Not Found`  
**Response** `409 Conflict` — new code already taken.

---

#### `DELETE /suppliers/groups/{group_id}`

Delete a supplier group.

> **Note:** Deletion is blocked if any suppliers are currently assigned to the group. Unassign them first (`PUT /suppliers/{id}` with `"group_id": null`).

**Response** `200 OK` — `{ "data": true }`  
**Response** `404 Not Found`  
**Response** `409 Conflict` — suppliers still assigned.

---

### Updated Supplier Endpoints

#### `GET /suppliers/`

Now accepts an additional query parameter:

| Param      | Type | Description               |
| ---------- | ---- | ------------------------- |
| `group_id` | int  | Filter suppliers by group |

#### `POST /suppliers/` · `PUT /suppliers/{id}`

Both now accept `group_id` in the request body (optional integer, `null` to unassign).

#### Supplier response shape (new fields)

```json
{
  "id": 42,
  "group_id": 1,
  "group": {
    "id": 1,
    "code": "GRP01",
    "name": "Main Suppliers",
    "advance_account_code": "1.1.05.001",
    "advance_account_name": "Anticipos a proveedores",
    "discount_account_code": "5.1.03.001",
    "discount_account_name": "Descuentos en compras",
    ...
  },
  ...
}
```

---

## Usage Examples

### 1 — Create a group with accounting accounts

```bash
curl -X POST http://localhost:8002/api/v1/suppliers/groups/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "IMPORT",
    "name": "Import Suppliers",
    "advance_account_id": 12,
    "discount_account_id": 15
  }'
```

### 2 — Assign a supplier to the group

```bash
curl -X PUT http://localhost:8002/api/v1/suppliers/42 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"group_id": 1}'
```

### 3 — List suppliers in a group

```bash
curl "http://localhost:8002/api/v1/suppliers/?group_id=1" \
  -H "Authorization: Bearer $TOKEN"
```

### 4 — Remove a supplier from its group

```bash
curl -X PUT http://localhost:8002/api/v1/suppliers/42 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"group_id": null}'
```

### 5 — Delete a group (after unassigning all suppliers)

```bash
curl -X DELETE http://localhost:8002/api/v1/suppliers/groups/1 \
  -H "Authorization: Bearer $TOKEN"
```
