# Supplier Credit Note Module

Este módulo permite registrar Notas de Crédito de Proveedores, asociándolas a una Compra (`Purchase`) y a un Proveedor (`Supplier`). Funciona de manera análoga al módulo de Notas de Crédito de Clientes, incluyendo la integración con firma electrónica (si aplica para emisión propia) y la generación automática de Pagos a Proveedores (`BillPayment`) si la razón es un descuento.

## Base URL

`/api/v1/supplier-credit-notes`

---

## 1. Crear Nota de Crédito de Proveedor

**Endpoint:** `POST /`

Crea una nueva nota de crédito asociada a una compra existente.

**Body (JSON):**

```json
{
  "document": {
    "id": 123, // ID de la Compra (Purchase)
    "type": "purchase" // Siempre "purchase"
  },
  "tipo_nc": "valorada", // Tipo: "valorada", "devolucion", etc.
  "issue_date": "2023-10-27", // Fecha de emisión
  "due_date": "2023-11-27", // (Opcional) Fecha de vencimiento
  "payment_date": null, // (Opcional)
  "notes": "Nota adicional",
  "terms_conditions": "Términos...",
  "status": "draft", // Estado inicial (draft, sent, authorized)
  "reason": "Descuento por pronto pago", // Si contiene "descuento", crea pago automático
  "payment_method": "credit_card", // (Opcional)
  "supplier_credit_note_number": "001-002-000000123", // Número del documento físico del proveedor

  "subtotal_15": 100.0,
  "subtotal_5": 0.0,
  "subtotal_0": 0.0,
  "subtotal_objeto": 0.0,
  "subtotal_exento": 0.0,
  "subtotal_sin_impuestos": 100.0,

  "iva_amount_15": 15.0,
  "iva_amount_5": 0.0,
  "ice_amount": "0",
  "irbpnr_amount": 0.0,

  "discount_amount": 0.0,
  "total_amount": 115.0,

  "items": [
    {
      "product_id": 45, // (Opcional) ID del producto
      "service_id": null, // (Opcional) ID del servicio
      "description": "Devolución Item A",
      "quantity": 2,
      "unit_price": 50.0,
      "discount_percentage": 0,
      "subtotal": 100.0,
      "iva_amount": 15.0,
      "ice_amount": 0,
      "irbpnr_amount": 0,
      "total_amount": 115.0,
      "paga_iva": true
    }
  ],
  "environment": "1" // 1: Pruebas, 2: Producción (SRI)
}
```

**Respuesta (JSON):**

```json
{
  "data": {
    "id": 1,
    "company_id": 1,
    "credit_note_number": "001-002-000000123",
    "purchase_id": 123,
    "document_type": "purchase",
    "tipo_nc": "valorada",
    "supplier_name": "Proveedor Ejemplo S.A.",
    "status": "draft",
    "total_amount": 115.00,
    "items": [...],
    "created_at": "2023-10-27T10:00:00Z"
    // ... otros campos
  },
  "message": "Nota de crédito creada exitosamente"
}
```

---

## 2. Listar Notas de Crédito de Proveedores

**Endpoint:** `GET /`

**Parámetros de Query:**

- `page`: Número de página (default 1)
- `size`: Tamaño de página (default 10)
- `search`: Término de búsqueda (por número o notas)
- `supplier_id`: Filtrar por proveedor específico

**Respuesta (JSON):**

```json
{
  "data": [
    {
      "id": 1,
      "credit_note_number": "001-002-000000123",
      "supplier_name": "Proveedor Ejemplo S.A.",
      "total_amount": 115.0,
      "status": "draft",
      "issue_date": "2023-10-27"
      // ...
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1,
  "message": "Lista de notas de crédito de proveedores obtenida"
}
```

---

## 3. Obtener Nota de Crédito por ID

**Endpoint:** `GET /{id}`

**Respuesta (JSON):**

```json
{
  "data": {
    "id": 1
    // ... detalles completos incluyendo items, purchase y supplier
  },
  "message": "Nota de crédito obtenida"
}
```

---

## 4. Actualizar Nota de Crédito

**Endpoint:** `PUT /{id}`

**Body (JSON):**
(Campos opcionales, items no actualizables en este endpoint usualmente, solo cabecera)

```json
{
  "issue_date": "2023-10-28",
  "notes": "Corrección de nota",
  "supplier_credit_note_number": "001-002-000000124"
}
```

---

## 5. Actualizar Estado

**Endpoint:** `PATCH /{id}/status`

**Body (JSON):**

```json
{
  "status": "sent", // Al cambiar a SENT, se dispara proceso de firma si aplica
  "notes": "Enviando a SRI"
}
```

---

## 6. Cancelar Nota de Crédito

**Endpoint:** `PATCH /{id}/cancel`

Marca la nota como cancelada (InvoiceStatus.CANCELLED).

---

## 7. Eliminar Nota de Crédito

**Endpoint:** `DELETE /{id}`

Elimina el registro de la base de datos.

---

## 8. WebSocket (Tiempo Real)

**Endpoint:** `ws://<host>:<port>/api/v1/supplier-credit-notes/ws/{id}`

Permite monitorear el estado de una nota de crédito en tiempo real, ideal para esperar la **autorización** o **rechazo** del SRI sin tener que hacer polling manual desde el frontend.

**Comportamiento del Web Service:**

1.  **Conexión**: Al establecer la conexión WS, envía inmediatamente un frame con el estado actual.
2.  **Polling Interno**: El servidor consulta la base de datos cada **3 segundos** para verificar si hay cambios en el estado (`status`), si se generó la clave de acceso (`access_code`) o el XML firmado (`xml_content`).
3.  **Actualizaciones**: Envía un JSON con los datos en cada intervalo.
4.  **Cierre Automático**: Si el documento alcanza un estado final (`authorized`, `rejected`, `cancelled`), envía el último mensaje con `"is_final": true` y cierra la conexión.

**Ejemplo de JSON recibido:**

**Estado en proceso (ej. Enviado):**

```json
{
  "status": "sent",
  "access_code": null,
  "xml_content": null,
  "is_final": false
}
```

**Estado Final (Autorizado):**

```json
{
  "status": "authorized",
  "access_code": "27102023041793138865001...",
  "xml_content": "<?xml version=\"1.0\" encoding=\"UTF-8\"?><authorization>...</authorization>",
  "is_final": true
}
```

**Estado Final (Rechazado):**
En caso de rechazo, se incluye el mensaje de error del SRI.

```json
{
  "status": "rejected",
  "access_code": null,
  "xml_content": null,
  "is_final": true,
  "sri_message": "[{\"identificador\":\"43\",\"mensaje\":\"CLAVE DE ACCESO NO REGISTRADA...\"}]"
}
```

---

## Integración Automática

- **Firma Electrónica:** Si el estado cambia de `draft` a `sent`, el sistema intentará firmar electrónicamente el documento (útil para Liquidaciones de Compra o escenarios de emisión propia).
- **Pago de Descuento:** Al crear la nota, si el campo `reason` contiene la palabra "descuento" (case-insensitive), el sistema buscará las Cuentas por Pagar (`AccountPayable`) de la compra origen y creará automáticamente un Pago a Proveedor (`BillPayment`) por el valor de la nota de crédito, reduciendo la deuda.
