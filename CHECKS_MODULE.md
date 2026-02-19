# Módulo de Cheques (Checks Module)

Este documento detalla la implementación, uso y estructura de datos del nuevo módulo de Cheques.

## 1. Descripción General

El módulo de Cheques permite la gestión completa del ciclo de vida de los cheques emitidos por la empresa, integrándose automáticamente con la contabilidad y los módulos de Compras y Cuentas por Pagar.

### Estados del Cheque

El cheque pasa por los siguientes estados (`CheckStatus`):

- **`DRAFT` (Borrador)**: El cheque se ha creado pero no tiene impacto contable.
- **`ISSUED` (Emitido)**: El cheque se ha entregado al beneficiario. Se genera asiento contable (Debita CxP / Acredita Cheques Girados).
- **`CLEARED` (Cobrado)**: El cheque ha sido cobrado en el banco. Se genera asiento contable (Debita Cheques Girados / Acredita Banco).
- **`VOID` (Anulado)**: El cheque ha sido anulado. Se reversan los asientos contables si fue emitido.

## 2. Endpoints y Estructuras JSON

Base URL: `/api/v1/checks`

### 2.1 Listar Cheques

**GET** `/api/v1/checks/`

Permite obtener una lista paginada de cheques con opciones de filtrado.

**Parámetros de Query (Filtros):**

- `page`: Número de página (default: 1)
- `size`: Tamaño de página (default: 10, max: 100)
- `status`: Filtrar por estado (`DRAFT`, `ISSUED`, `CLEARED`, `VOID`)
- `supplier_id`: Filtrar por ID de proveedor

**Ejemplo de Respuesta (JSON):**

```json
{
  "items": [
    {
      "bank_account_id": 1,
      "supplier_id": 5,
      "purchase_id": 102,
      "account_payable_id": 50,
      "check_number": "000123",
      "amount": 1500.0,
      "issue_date": "2023-10-25",
      "due_date": "2023-10-30",
      "notes": "Pago factura octubre",
      "id": 10,
      "company_id": 1,
      "point_emission_id": null,
      "status": "DRAFT",
      "cleared_date": null,
      "journal_id": null,
      "created_by": 2,
      "created_at": "2023-10-25T10:00:00",
      "updated_at": null,
      "supplier_name": "Proveedores S.A.",
      "bank_account_name": "Banco Pichincha Cta Cte"
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10
}
```

---

### 2.2 Crear Cheque (Borrador)

**POST** `/api/v1/checks/`

Crea un nuevo cheque en estado `DRAFT`. Valida que el proveedor y la cuenta bancaria existan. Si se vincula a una Cuenta por Pagar (`account_payable_id`), valida que el monto no exceda el saldo.

**Payload de Entrada (JSON):**

```json
{
  "bank_account_id": 1,
  "supplier_id": 5,
  "purchase_id": 102, // Opcional
  "account_payable_id": 50, // Opcional, recomendado para vincular a deuda
  "check_number": "000123",
  "amount": 1500.0,
  "issue_date": "2023-10-25",
  "due_date": "2023-10-30",
  "notes": "Pago factura 001-001-12345"
}
```

**Respuesta:** Objeto `Check` completo (ver ejemplo en Listar).

---

### 2.3 Emitir Cheque (Contabilizar)

**POST** `/api/v1/checks/{id}/issue`

Transiciona el cheque de `DRAFT` a `ISSUED`.

- Genera asiento contable automático.
- **DEBE**: Cuentas por Pagar Proveedor
- **HABER**: Cheques Girados (Pasivo Transitorio 2110-01)

**Payload de Entrada:**
Cuerpo vacío `{}` o nulo.

**Respuesta:** Objeto `Check` actualizado con estado `ISSUED` y `journal_id`.

---

### 2.4 Efectivizar/Cobrar Cheque

**POST** `/api/v1/checks/{id}/clear`

Transiciona el cheque de `ISSUED` a `CLEARED`. Indica que el dinero realmente salió del banco.

- Genera asiento contable automático.
- **DEBE**: Cheques Girados (2110-01)
- **HABER**: Banco (Activo)

**Payload de Entrada (JSON):**

```json
{
  "cleared_date": "2023-11-02" // Fecha real del cobro en banco
}
```

**Respuesta:** Objeto `Check` actualizado con estado `CLEARED` y `cleared_date`.

---

### 2.5 Anular Cheque

**POST** `/api/v1/checks/{id}/void`

Transiciona el cheque a `VOID`.

- Si estaba `ISSUED`: Genera un asiento de reverso (Debita Cheques Girados / Acredita CxP) y restaura el saldo de la cuenta por pagar.
- Si estaba `DRAFT`: Solo cambia el estado.

**Payload de Entrada (JSON):**

```json
{
  "reason": "Error en el monto"
}
```

**Respuesta:** Objeto `Check` actualizado con estado `VOID`.

## 3. Lógica Contable Automática

El sistema gestiona automáticamente la cuenta puente "Cheques Girados".

1.  **Cuenta Puente**: Se utiliza/crea automáticamente la cuenta contable `2110-01` (Cheques Girados) como un Pasivo.
2.  **Validaciones**:
    - No se puede emitir un cheque si el proveedor no tiene configurada una cuenta contable (se verifica el Grupo de Proveedor).
    - No se puede limpiar un cheque si la Cuenta Bancaria no tiene una cuenta contable asociada.
