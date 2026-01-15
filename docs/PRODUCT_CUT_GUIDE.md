# Product Cut Functionality Guide (Cortés de Productos)

This functionality allows recording and authorizing stock transfers between warehouses using a "Product Cut" document.

## Base URL

`GET /api/v1/product_cuts`

## Endpoints

### 1. List Product Cuts

**URL:** `GET /product_cuts/`
**Filters:**

- `status` (Optional): `PENDING`, `AUTHORIZED`, `CANCELLED`
- `point_emission_id` (Optional): Filter by emission point ID.
- Pagination params: `page`, `size`

**Response:** List of `ProductCutResponse` objects.

---

### 2. Create Product Cut

**URL:** `POST /product_cuts/`
**JSON Body:**

```json
{
  "origin_warehouse_id": 1,
  "destination_warehouse_id": 2,
  "items": [
    {
      "product_id": 10,
      "quantity": 5.0
    }
  ],
  "observations": "Optional observations here"
}
```

**Notes:** State defaults to `PENDING`. Origin and Destination warehouses must be different.

---

### 3. Update Product Cut

**URL:** `PUT /product_cuts/{id}`
**Notes:** Only allowed if status is `PENDING`.
**JSON Body (Partial update supported):**

```json
{
  "origin_warehouse_id": 1,
  "destination_warehouse_id": 3,
  "items": [
    {
      "product_id": 10,
      "quantity": 10.0
    },
    {
      "product_id": 11,
      "quantity": 2.0
    }
  ],
  "observations": "Updated observations"
}
```

**Upsert Logic for Items:**

- If `product_id` matches an existing item in the cut, its `quantity` is updated.
- If `product_id` is new, a new item is added to the cut.

---

### 4. Authorize Product Cut

**URL:** `POST /product_cuts/{id}/authorize`
**Notes:**

- Only allowed if status is `PENDING`.
- **Triggers Stock Movements:** Records a `TRANSFER` movement in the origin (OUTPUT) and destination (INPUT) warehouses.
- Sets `authorized_at` and `authorized_by_id`.

---

### 5. Cancel Product Cut

**URL:** `POST /product_cuts/{id}/cancel`
**Notes:** Only allowed if status is `PENDING`.

---

### 6. Delete Product Cut

**URL:** `DELETE /product_cuts/{id}`
**Notes:** Only allowed if status is `PENDING`. Permanently removes the record.

---

## Response Objects

### ProductCutResponse

```json
{
  "id": 1,
  "status": "PENDING",
  "origin_warehouse_id": 1,
  "destination_warehouse_id": 2,
  "created_by_id": 5,
  "authorized_by_id": null,
  "created_at": "2024-01-13T22:00:00",
  "authorized_at": null,
  "observations": "Optional observations here",
  "items": [
    {
      "id": 1,
      "product_id": 10,
      "quantity": 5.0,
      "product": { "code": "PRD01", "name": "Product Name" }
    }
  ],
  "origin_warehouse": { "name": "Main Warehouse" },
  "destination_warehouse": { "name": "Showroom" }
}
```
