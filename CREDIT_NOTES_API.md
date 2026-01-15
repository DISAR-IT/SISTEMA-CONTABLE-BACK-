# Documentación API de Notas de Crédito

API para la gestión de notas de crédito vinculadas a comprobantes de venta (Facturas y Notas de Venta). La versión actual está optimizada para recibir únicamente los campos mínimos necesarios.

**Ruta Base:** `/api/v1/credit_notes`

---

## Endpoints

### 1. Listar Notas de Crédito

Retorna una lista paginada de todas las notas de crédito de la empresa, incluyendo los datos completos del cliente y el documento origen.

- **Método:** `GET`
- **Ruta:** `/`
- **Filtros (Query Params):**
  - `page` (int, default: 1): Número de página.
  - `size` (int, default: 10): Cantidad de registros por página.
  - `search` (string): Busca por número de nota de crédito o notas internas.

#### Ejemplo de Respuesta

```json
{
  "data": [
    {
      "id": 5,
      "credit_note_number": "001-001-000000005",
      "issue_date": "2024-01-15",
      "status": "authorized",
      "total_amount": 115.0,
      "client": {
        "id": 10,
        "full_name": "Juan Pérez",
        "identification": "1725556667",
        "email": "juan@example.com"
      },
      "document_info": {
        "id": 123,
        "type": "invoice",
        "number": "001-001-000000456"
      },
      "invoice": {
        "id": 123,
        "invoice_number": "001-001-000000456",
        "total_amount": 150.0
      }
    }
  ],
  "total": 1,
  "page": 1,
  "size": 10,
  "pages": 1
}
```

### 2. Detalle de Nota de Crédito

Retorna toda la información de una nota de crédito específica, incluyendo sus items.

- **Método:** `GET`
- **Ruta:** `/{id}`

### 3. Crear Nota de Crédito

Crea una nueva nota de crédito vinculada a un documento origen.

- **Método:** `POST`
- **Ruta:** `/`
- **Payload (JSON):**

```json
{
  "document": {
    "id": 123,
    "type": "invoice" // o "sales_note"
  },
  "tipo_nc": "valorada",
  "issue_date": "2024-01-15",
  "reason": "Descuento en producto",
  "items": [
    {
      "product_id": 1,
      "description": "Producto A",
      "quantity": 2,
      "unit_price": 10.0,
      "subtotal": 20.0,
      "iva_amount": 3.0,
      "total_amount": 23.0
    }
  ],
  "subtotal_15": 20.0,
  "subtotal_0": 0.0,
  "iva_amount_15": 3.0,
  "total_amount": 23.0
}
```

> [!NOTE]
> El backend obtiene automáticamente el `client_id` y el número del documento origen del sistema. No es necesario enviarlos.

### 4. Actualizar Nota de Crédito

Permite modificar campos básicos de una nota de crédito existente.

- **Método:** `PUT`
- **Ruta:** `/{id}`

### 5. Cancelar Nota de Crédito

Marca una nota de crédito como anulada.

- **Método:** `PATCH`
- **Ruta:** `/{id}/cancel`

---

## Servicio WebSocket (Tiempo Real)

Para monitorear el estado de la firma electrónica y autorización en tiempo real, se debe utilizar el endpoint de WebSocket. Esto evita realizar múltiples peticiones GET (polling) al servidor.

- **URL:** `ws://{host}/api/v1/credit_notes/ws/{credit_note_id}`
- **Comportamiento:**
  - Envía una actualización inicial inmediatamente tras la conexión.
  - Verifica cambios en el estado cada 3 segundos.
  - Se cierra automáticamente cuando el documento llega a un estado final (`authorized` o `rejected`).

#### Formato del Mensaje (JSON)

```json
{
  "status": "sent", // draft, sent, authorized, rejected, cancelled
  "access_code": "1501202604172287917600110010010000000051234567812",
  "credit_note_number": "001-001-000000005",
  "xml_content": "<?xml ... ?>", // Contenido del XML firmado
  "sri_message": null, // Errores detallados del SRI si los hay
  "notes": "Notas internas",
  "is_final": false // true si la conexión se va a cerrar tras este mensaje
}
```

---

## Estados (Status)

| Estado       | Descripción                                                               |
| :----------- | :------------------------------------------------------------------------ |
| `draft`      | Borrador inicial.                                                         |
| `sent`       | El documento ha sido enviado al microservicio de firma y está en proceso. |
| `authorized` | Documento autorizado exitosamente por el SRI.                             |
| `rejected`   | El SRI rechazó el documento. Ver `sri_message` para detalles.             |
| `cancelled`  | Documento anulado manualmente.                                            |
| `paid`       | Documento liquidado totalmente.                                           |

---

## Manejo de Errores

- **404 Not Found**: Si el documento origen o la nota de crédito no existe.
- **409 Conflict**: Si hay inconsistencias en los datos para la creación.
- **422 Unprocessable Entity**: Si faltan campos requeridos o el formato de fecha/número es inválido.
