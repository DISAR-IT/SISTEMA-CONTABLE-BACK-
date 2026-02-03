# Documentación del Módulo de Pagos a Proveedores (Bill Payments)

Este módulo gestiona el registro de pagos a proveedores (Cuentas por Pagar), permitiendo liquidar múltiples facturas o cuotas con distintas formas de pago. Su estructura y lógica son un espejo del módulo de Recibos de Cobro (Payment Receipts).

## Endpoints

### 1. Listar Pagos a Proveedores

Obtiene un listado paginado de los pagos registrados.

- **Método**: `GET`
- **URL**: `/bill-payments/`
- **Parámetros (Query)**:
  - `page` (int, default=1): Número de página.
  - `size` (int, default=10): Cantidad de registros por página.
  - `supplier_id` (int, optional): Filtrar por ID de proveedor.
  - `emission_point_id` (int, optional): Filtrar por punto de emisión.

- **Respuesta (JSON)**:

```json
{
  "data": [
    {
      "numero": 1,
      "proveedor": "Proveedora del Norte S.A.",
      "identificacion": "RUC-1790012345001",
      "fecha": "2023-10-25",
      "estado": "Procesado",
      "compras": "FAC - 001-001-000000123 - $ 150.00\nFAC - 001-001-000000124 - $ 50.00",
      "pagos": "Pago de facturas pendientes\nTRA - 123456 - $ 200.00",
      "$ Pago": 200.0,
      "$ Retenciones": 0.0,
      "$ Total": 200.0,
      "usuario_procesa": null
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1
}
```

---

### 2. Obtener Pago por ID

Obtiene el detalle completo de un pago específico.

- **Método**: `GET`
- **URL**: `/bill-payments/{id}`
- **Parámetros (Path)**:
  - `id` (int): ID del pago.

- **Respuesta (JSON)**:

```json
{
  "data": {
    "id": 1,
    "payment_number": "000000001",
    "company_id": 1,
    "supplier_id": 10,
    "date": "2023-10-25",
    "description": "Pago de facturas pendientes",
    "total_amount": 200.0,
    "created_at": "2023-10-25T10:00:00",
    "updated_at": "2023-10-25T10:00:00",
    "supplier": {
      "id": 10,
      "full_name": "Proveedora del Norte S.A.",
      "business_name": "Proveedora del Norte S.A.",
      "identification": "1790012345001"
    },
    "items": [
      {
        "id": 1,
        "bill_payment_id": 1,
        "accounts_payable_id": 50,
        "amount": 150.0,
        "payable": {
          "id": 50,
          "total_amount": 500.0,
          "balance": 350.0,
          "status": "partial",
          "date_due": "2023-11-30",
          "purchase": {
            "id": 20,
            "invoice_number": "001-001-000000123"
          }
        }
      },
      {
        "id": 2,
        "bill_payment_id": 1,
        "accounts_payable_id": 51,
        "amount": 50.0,
        "payable": {
          "id": 51,
          "total_amount": 50.0,
          "balance": 0.0,
          "status": "paid",
          "date_due": "2023-10-30",
          "purchase": {
            "id": 21,
            "invoice_number": "001-001-000000124"
          }
        }
      }
    ],
    "methods": [
      {
        "id": 1,
        "bill_payment_id": 1,
        "amount": 200.0,
        "payment_form_id": 1,
        "bank_account_id": 5,
        "payment_form": {
          "id": 1,
          "code": "20",
          "name": "Otros con utilización del sistema financiero"
        },
        "bank_account": {
          "id": 5,
          "account_number": "1234567890",
          "type": "corriente",
          "bank_name": "Banco Pichincha"
        }
      }
    ]
  },
  "message": null
}
```

---

### 3. Crear Pago

Registra un nuevo pago, actualizando los saldos de las cuentas por pagar asociadas.

- **Método**: `POST`
- **URL**: `/bill-payments/`
- **Body (JSON)**:

```json
{
  "supplier_id": 10,
  "date": "2023-10-25",
  "description": "Pago parcial facturas octubre",
  "total_amount": 200.0,
  "items": [
    {
      "accounts_payable_id": 50,
      "amount": 150.0
    },
    {
      "accounts_payable_id": 51,
      "amount": 50.0
    }
  ],
  "methods": [
    {
      "amount": 200.0,
      "payment_form_id": 1,
      "bank_account_id": 5
    }
  ]
}
```

> **Nota**: `total_amount` es opcional; si no se envía, se calcula sumando los items. Si se envía, debe coincidir con la suma de items y la suma de methods.

---

### 4. Actualizar Pago

Permite modificar la descripción o las formas de pago de un registro existente. **No se pueden modificar los items (facturas pagadas) ni el monto total.**

- **Método**: `PUT`
- **URL**: `/bill-payments/{id}`
- **Parámetros (Path)**:
  - `id` (int): ID del pago.
- **Body (JSON)**:

```json
{
  "description": "Corrección de descripción",
  "methods": [
    {
      "amount": 100.0,
      "payment_form_id": 1,
      "bank_account_id": 5
    },
    {
      "amount": 100.0,
      "payment_form_id": 2,
      "bank_account_id": null
    }
  ]
}
```

---

### 5. Eliminar Pago

Elimina el registro de pago y **revierte** los cambios en las cuentas por pagar (aumenta el saldo pendiente y restaura el estado si aplica).

- **Método**: `DELETE`
- **URL**: `/bill-payments/{id}`
- **Parámetros (Path)**:
  - `id` (int): ID del pago.
- **Respuesta (JSON)**:

```json
{
  "data": true,
  "message": "Pago eliminado exitosamente"
}
```

---

### 6. Listar Cuentas por Pagar Disponibles

Obtiene las cuentas por pagar pendientes de un proveedor (saldo > 0) para ser seleccionadas en un nuevo pago.

- **Método**: `GET`
- **URL**: `/bill-payments/available-payables`
- **Parámetros (Query)**:
  - `supplier_id` (int, required): ID del proveedor.

- **Respuesta (JSON)**: Lista de objetos `AccountPayable`.

```json
{
  "data": [
    {
      "supplier_id": 10,
      "purchase_id": 20,
      "date_issue": "2023-10-01",
      "date_due": "2023-11-30",
      "total_amount": 500.00,
      "balance": 500.00,
      "status": "pending",
      "currency": "USD",
      "id": 50,
      "created_at": "2023-10-01...",
      "company_id": 1,
      "supplier": {...},
      "purchase": {
         "id": 20,
         "invoice_number": "001-001-000000123"
      }
    }
  ],
  "total": 1,
  "page": 1,
  "size": 1,
  "pages": 1
}
```
