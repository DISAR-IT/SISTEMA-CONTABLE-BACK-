# Documentación Refactorización Cuentas por Pagar (Payables)

Este documento detalla los cambios realizados en el módulo de Cuentas por Pagar (`AccountPayable`) y las nuevas APIs implementadas.

## 1. Cambios en Modelos

### AccountPayable

Se ha modificado la relación de origen para las cuentas por pagar.

- **Eliminado**: `purchase_settlement_id` (Relación con `PurchaseSettlement`).
- **Agregado**: `purchase_id` (Relación directa con `Purchase`).

Esto permite vincular directamente las cuotas de pago a una Compra (`Purchase`).

## 2. Nuevas APIs

### 2.1 Actualizar Cronograma de Pagos (Cuotas)

Permite editar las fechas de vencimiento y montos de las cuotas asociadas a una compra.

**Endpoint:** `PUT /api/v1/payables/purchases/{purchase_id}/schedule`

**Payload (Body):**
Lista de objetos con `id` (de la cuota), `amount` y `date_due`.

```json
[
  {
    "id": 101,
    "date_due": "2024-02-15",
    "amount": 500.0
  },
  {
    "id": 102,
    "date_due": "2024-03-15",
    "amount": 500.0
  }
]
```

**Validaciones:**

- La suma de los montos debe coincidir con el total de la compra (implementación base valida montos).
- No se pueden editar cuotas que no pertenezcan a la compra especificada.
- Se recalcula el saldo (`balance`) de cada cuota asumiendo que los pagos previos se mantienen.

---

### 2.2 Reporte de Cuentas por Pagar

Obtiene un reporte detallado de cuentas por pagar, agrupadas por Compra o Manuales.

**Endpoint:** `GET /api/v1/payables/report`

**Parámetros (Query Params):**

- `supplier_id` (int, opcional): Filtrar por proveedor.
- `date_from` (date, opcional): Filtrar desde fecha de emisión.
- `date_to` (date, opcional): Filtrar hasta fecha de emisión.
- `status` (str, opcional): `pending`, `paid`, `partial`.

**Respuesta (Ejemplo):**

```json
[
  {
    "purchase_id": 123,
    "payable_id": null,
    "type": "PURCHASE", // o "MANUAL"
    "date_issue": "2024-01-01",
    "date_due": "2024-03-01", // Próximo vencimiento
    "total_amount": 1000.00,
    "total_balance": 500.00,
    "total_installments": 2,
    "paid_installments": 1,
    "pending_installments": 1,
    "installment_progress": "1/2",
    "supplier": {
      "id": 5,
      "business_name": "Proveedor ABC",
      "identification": "1790000000001"
    },
    "purchase": {
      "id": 123,
      "invoice_number": "001-001-123456789",
      "authorization_number": "1234567890..."
    },
    "installments": [ ... ]
  }
]
```

## 3. Schemas Actualizados

### AccountPayable (Schemas)

- Se actualizó `AccountPayableBase`, `Create` y `Update` para usar `purchase_id` en lugar de `purchase_settlement_id`.
