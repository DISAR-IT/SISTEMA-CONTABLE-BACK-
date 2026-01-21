# Referral Guide API (Guías de Remisión)

Este documento detalla el funcionamiento de las APIs para la gestión de Guías de Remisión.

## 1. Listado de Guías de Remisión

**Endpoint:** `GET /api/v1/referral-guides/`

### Parámetros de Filtro (Query Params)

| Parámetro    | Tipo     | Descripción                                                |
| ------------ | -------- | ---------------------------------------------------------- |
| `page`       | `int`    | Número de página (default: 1)                              |
| `size`       | `int`    | Cantidad de registros por página (default: 10)             |
| `search`     | `string` | Búsqueda por secuencial, placa o motivo                    |
| `start_date` | `date`   | Fecha de emisión desde (YYYY-MM-DD)                        |
| `end_date`   | `date`   | Fecha de emisión hasta (YYYY-MM-DD)                        |
| `status`     | `enum`   | Estado de la guía (`Procesado`, `Distribuido`, `Recibido`) |
| `sri_status` | `enum`   | Estado SRI (`Pendiente`, `Autorizado`, `Anulado`)          |
| `client_id`  | `int`    | Filtrar por ID de cliente                                  |

### Ejemplo de Respuesta

```json
{
  "data": [
    {
      "id": 1,
      "type": "VENTA",
      "client_id": 5,
      "departure_point": "Quito",
      "arrival_point": "Guayaquil",
      "sequential": "001-001-000000001",
      "issue_date": "2026-01-20",
      "start_date": "2026-01-20",
      "end_date": "2026-01-21",
      "plate": "ABC-1234",
      "status": "Procesado",
      "sri_status": "Pendiente",
      "items": [
        {
          "id": 1,
          "product_id": 10,
          "code": "P001",
          "name": "Producto Ejemplo",
          "quantity": 5,
          "unit_measure": "UN"
        }
      ],
      "client": {
        "id": 5,
        "full_name": "Juan Perez",
        "identification": "1712345678"
      }
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1,
  "message": "Listado de guías de remisión"
}
```

---

## 2. Crear Guía de Remisión

**Endpoint:** `POST /api/v1/referral-guides/`

### Datos Requeridos (JSON)

| Campo                | Tipo     | Requerido | Descripción                   |
| -------------------- | -------- | --------- | ----------------------------- |
| `type`               | `string` | Sí        | `TRANSFERENCIA` o `VENTA`     |
| `issue_date`         | `date`   | Sí        | Fecha de emisión (YYYY-MM-DD) |
| `start_date`         | `date`   | Sí        | Fecha inicio transporte       |
| `end_date`           | `date`   | Sí        | Fecha fin transporte          |
| `plate`              | `string` | Sí        | Placa del vehículo            |
| `client_id`          | `int`    | No        | ID del cliente receptor       |
| `departure_point`    | `string` | No        | Punto de partida              |
| `arrival_point`      | `string` | No        | Punto de llegada              |
| `items`              | `array`  | Sí        | Lista de productos (mínimo 1) |
| `items[].product_id` | `int`    | Sí        | ID del producto               |
| `items[].quantity`   | `int`    | Sí        | Cantidad (> 0)                |
| `reason`             | `string` | No        | Motivo del traslado           |
| `route`              | `string` | No        | Ruta del transporte           |

### Ejemplo de Request (Creación)

```json
{
  "type": "VENTA",
  "client_id": 5,
  "departure_point": "Almacen Central",
  "arrival_point": "Sucursal Norte",
  "issue_date": "2026-01-20",
  "start_date": "2026-01-20",
  "end_date": "2026-01-21",
  "plate": "PBC-4321",
  "reason": "Entrega de mercadería",
  "route": "Av. Occidental - Panamericana Norte",
  "items": [
    {
      "product_id": 1,
      "quantity": 10
    }
  ]
}
```

---

## 3. Obtener Detalle de Guía

**Endpoint:** `GET /api/v1/referral-guides/{guide_id}`

Retorna el JSON completo de la guía de remisión incluyendo sus ítems y relaciones expandidas (cliente, proveedor, etc).

---

## 4. Actualizar Guía de Remisión

**Endpoint:** `PUT /api/v1/referral-guides/{guide_id}`

Permite actualizar campos opcionales o corregir datos antes de la autorización.

### Ejemplo de Request (Actualización)

```json
{
  "plate": "XYZ-9876",
  "status": "Distribuido"
}
```

---

## 5. Eliminar Guía de Remisión

**Endpoint:** `DELETE /api/v1/referral-guides/{guide_id}`

**Regla de Negocio:** No se puede eliminar una guía que ya ha sido marcada como `Autorizado` por el SRI.

---

## Estados (Enums)

### ReferralGuideStatus

- `Procesado`: Guía creada.
- `Distribuido`: En camino.
- `Recibido`: Mercadería entregada.

### ReferralGuideSriStatus

- `Pendiente`: Aún no enviada al SRI.
- `Autorizado`: Aprobada por el SRI (genera código de acceso).
- `Anulado`: Guía invalidada.
