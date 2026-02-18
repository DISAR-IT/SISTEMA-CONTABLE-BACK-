# Retention Types — CRUD Reference

## Overview

**Retention Types** (`/api/v1/retentions/types`) define the catalog of tax withholding types a company applies (e.g., IVA 30%, Renta 1%). Each type can optionally be linked to an accounting account (`account_id`) and/or a specific emission point (`point_emission_id`).

---

## Data Model

| Field               | Type     | Required  | Description                             |
| ------------------- | -------- | --------- | --------------------------------------- |
| `id`                | int      | auto      | Primary key                             |
| `company_id`        | int      | auto      | Set from auth header                    |
| `name`              | string   | ✓         | Display name (max 100 chars)            |
| `type`              | string   | ✓         | Category: `"VAT"`, `"Income Tax"`, etc. |
| `percentage`        | decimal  | ✓         | Retention percentage (0–100)            |
| `sri_code`          | string   | ✓         | SRI tax code (max 20 chars)             |
| `point_emission_id` | int      | optional  | FK → establishments                     |
| `account_id`        | int      | optional  | FK → accounts (accounting account)      |
| `account_code`      | string   | read-only | Code of the linked account              |
| `account_name`      | string   | read-only | Name of the linked account              |
| `created_at`        | datetime | auto      |                                         |
| `updated_at`        | datetime | auto      |                                         |

---

## Endpoints

### `GET /api/v1/retentions/types`

List all retention types for the company.

**Headers required:**

```
X-Company-ID: <company_id>
Authorization: Bearer <token>
```

**Response:**

```json
{
  "data": [
    {
      "id": 1,
      "company_id": 1,
      "name": "Retención IVA 30%",
      "type": "VAT",
      "percentage": "30.00",
      "sri_code": "721",
      "point_emission_id": null,
      "account_id": 5,
      "account_code": "2.1.07.01",
      "account_name": "Retenciones IVA por Pagar",
      "created_at": "2025-01-01T00:00:00Z",
      "updated_at": null
    }
  ],
  "total": 1,
  "page": 1,
  "size": 1,
  "pages": 1,
  "message": "Tipos de retención obtenidos"
}
```

---

### `POST /api/v1/retentions/types`

Create a new retention type.

**Request body:**

```json
{
  "name": "Retención IVA 30%",
  "type": "VAT",
  "percentage": "30.00",
  "sri_code": "721",
  "point_emission_id": null,
  "account_id": 5
}
```

> `account_id` and `point_emission_id` are **optional**. Send `null` or omit them to leave unassigned.

**Response:** `200 OK`

```json
{
  "data": {
    "id": 1,
    "company_id": 1,
    "name": "Retención IVA 30%",
    "type": "VAT",
    "percentage": "30.00",
    "sri_code": "721",
    "point_emission_id": null,
    "account_id": 5,
    "account_code": "2.1.07.01",
    "account_name": "Retenciones IVA por Pagar",
    "created_at": "2025-01-01T00:00:00Z",
    "updated_at": null
  },
  "message": "Tipo de retención creado"
}
```

---

### `PUT /api/v1/retentions/types/{rt_id}`

Update an existing retention type. Send only the fields you want to change (partial update).

**Request body (all fields optional):**

```json
{
  "name": "Retención IVA 70%",
  "percentage": "70.00",
  "account_id": 8
}
```

To **remove** the linked account, send:

```json
{
  "account_id": null
}
```

**Response:** `200 OK` — same structure as POST response.

---

### `DELETE /api/v1/retentions/types/{rt_id}`

Delete a retention type.

> ⚠️ **Warning:** If this retention type is referenced by existing retention items, the delete will fail with a database FK constraint error. Remove or reassign those items first.

**Response:**

```json
{
  "data": null,
  "message": "Tipo de retención eliminado"
}
```

---

## Filters

The `GET /types` endpoint currently returns **all** retention types for the company (no pagination). To filter client-side:

| Filter            | How                                           |
| ----------------- | --------------------------------------------- |
| By type           | Check `type` field (`"VAT"` / `"Income Tax"`) |
| By SRI code       | Check `sri_code` field                        |
| By emission point | Check `point_emission_id` field               |
| By account        | Check `account_id` field                      |

---

## Common Retention Types (Ecuador SRI)

| `sri_code` | `type`       | Description                         |
| ---------- | ------------ | ----------------------------------- |
| `721`      | `VAT`        | Retención IVA 30%                   |
| `723`      | `VAT`        | Retención IVA 70%                   |
| `725`      | `VAT`        | Retención IVA 100%                  |
| `303`      | `Income Tax` | Honorarios profesionales 10%        |
| `304`      | `Income Tax` | Servicios predomina mano de obra 2% |
| `310`      | `Income Tax` | Arrendamiento bienes inmuebles 8%   |
| `312`      | `Income Tax` | Transferencia de bienes muebles 1%  |

---

## Notes

- `company_id` is **never sent in the body** — it is always read from the `X-Company-ID` header automatically.
- `account_code` and `account_name` in the response are **read-only** — they are populated from the linked account record. To change them, update `account_id`.
- There is no `is_active` flag on retention types. To deactivate a type, delete it or stop assigning it to new retentions.
