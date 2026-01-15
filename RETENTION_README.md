# API de Retenciones

Este módulo permite gestionar las retenciones emitidas por la empresa, incluyendo los tipos de retención y los documentos de retención propiamente dichos.

## Tipos de Retención

### Obtener Tipos de Retención

- **Endpoint**: `GET /api/v1/retentions/types`
- **Filtros**: Ninguno (devuelve todos los de la empresa).
- **Respuesta**: `ListResponse[RetentionTypeResponse]`

### Crear Tipo de Retención

- **Endpoint**: `POST /api/v1/retentions/types`
- **Cuerpo (JSON)**:

```json
{
  "name": "Retención IVA 100%",
  "type": "VAT",
  "percentage": 100.0,
  "sri_code": "2",
  "point_emission_id": 1
}
```

## Retenciones

### Listar Retenciones

- **Endpoint**: `GET /api/v1/retentions/`
- **Parámetros de Consulta (Filtros)**:
  - `page`: Número de página (default: 1).
  - `size`: Tamaño de página (default: 10).
  - `search`: Búsqueda por número de autorización o código de acceso.
  - `supplier_id`: Filtrar por proveedor.
  - `status`: Filtrar por estado (`draft`, `sent`, `authorized`, `rejected`).
- **Respuesta**: `ListResponse[RetentionResponse]` (Incluye información extendida de `supplier` y `purchase`).

### Obtener Retención

- **Endpoint**: `GET /api/v1/retentions/{id}`
- **Respuesta**: `DataResponse[RetentionResponse]`
- **Detalle**: Devuelve la información completa de la retención, incluyendo items, datos del proveedor y datos principales de la compra asociada.

### Ejemplo de Respuesta (RetentionResponse)

```json
{
  "id": 123,
  "point_emission_id": 1,
  "payment_form_id": 1,
  "supplier_id": 5,
  "purchase_id": 12,
  "issue_date": "2026-01-14",
  "subtotal": 100.0,
  "taxable_total": 100.0,
  "replaceable_total": 0.0,
  "iva": 12.0,
  "no_authorization": "001-001-000000001",
  "access_code": "1401202607179000000000120010010000000011234567819",
  "authorized_date": "2026-01-14T22:15:00",
  "status": "authorized",
  "sri_message": null,
  "company_id": 1,
  "created_by": 2,
  "items": [
    {
      "id": 1,
      "retention_type_id": 1,
      "tax_base": 100.0,
      "percentage": 30.0,
      "retained_value": 30.0,
      "retention_type": {
        "id": 1,
        "name": "Retención IR 30%",
        "type": "Income Tax",
        "percentage": 30.0,
        "sri_code": "312",
        "company_id": 1
      }
    }
  ],
  "supplier": {
    "id": 5,
    "identification": "1790000000001",
    "full_name": "PROVEEDOR EJEMPLO S.A.",
    "email": "contacto@proveedor.com"
  },
  "purchase": {
    "id": 12,
    "invoice_number": "001-005-000000789",
    "issue_date": "2026-01-10",
    "total_amount": 112.0,
    "status": "completed"
  }
}
```

### Crear Retención

- **Endpoint**: `POST /api/v1/retentions/`
- **Cuerpo (JSON)**:

```json
{
  "point_emission_id": 1,
  "payment_form_id": 1,
  "supplier_id": 5,
  "purchase_id": 12,
  "issue_date": "2026-01-14",
  "subtotal": 100.0,
  "taxable_total": 100.0,
  "replaceable_total": 0.0,
  "iva": 12.0,
  "items": [
    {
      "retention_type_id": 1,
      "tax_base": 100.0,
      "percentage": 30.0,
      "retained_value": 30.0
    }
  ]
}
```

### Actualizar Estado (Enviar al SRI)

Para procesar una retención y enviarla al SRI, se debe cambiar el estado de `draft` a `sent`.

- **Endpoint**: `PATCH /api/v1/retentions/{id}/status`
- **Cuerpo (JSON)**:

```json
{
  "status": "sent",
  "ambient": 2
}
```

Esto disparará un proceso en segundo plano para la firma electrónica y el envío al SRI.

## Detalles de Referencia

### Estados de Retención (`status`)

Los documentos de retención pasan por los siguientes estados:

| Estado       | Descripción                                                                                 |
| :----------- | :------------------------------------------------------------------------------------------ |
| `draft`      | Borrador inicial. Los datos pueden ser modificados o eliminados.                            |
| `sent`       | Documento enviado al SRI. Está en proceso de validación. No se puede editar.                |
| `authorized` | Documento autorizado legalmente por el SRI. Tiene validez tributaria. No se puede eliminar. |
| `rejected`   | Documento rechazado por el SRI debido a errores en la firma o validación.                   |

### Tipos de Retención (`type`)

Se definen principalmente dos categorías en la plataforma para efectos de reporte y validación:

- **VAT (IVA)**: Retención aplicada al Impuesto al Valor Agregado.
- **Income Tax (RENTA)**: Retención aplicada al Impuesto a la Renta.

### Tipos de Ambiente (`ambient`)

Utilizado en la actualización de estado a `sent` para indicar a qué servidor del SRI se debe enviar el documento:

- `1`: **Pruebas** (Ambiente de desarrollo/test).
- `2`: **Producción** (Ambiente real con validez legal).

---

---

### Eliminar Retención

- **Endpoint**: `DELETE /api/v1/retentions/{id}`
- **Nota**: Solo se pueden eliminar retenciones que no han sido autorizadas aún. Eliminar una retención también eliminará sus items asociados.

## Monitoreo en Tiempo Real (WebSockets)

Para monitorear el progreso de la firma electrónica y la autorización del SRI de una retención, se puede utilizar el WebSocket dedicado.

### Conexión

- **URL**: `ws://[host]/api/v1/retentions/ws/{retention_id}`
- **Protocolo**: `ws` (o `wss` en producción).

### Flujo de Uso

1. El frontend realiza la petición `PATCH /status` para mover la retención a `sent`.
2. Inmediatamente, el frontend abre una conexión WebSocket a `/ws/{retention_id}`.
3. El servidor enviará actualizaciones cada 3 segundos (o cuando cambie el estado).
4. El proceso termina y la conexión se cierra automáticamente cuando el estado es `authorized` o `rejected`.

### Mensajes del Servidor (JSON)

El servidor envía un objeto con el estado actual del documento:

```json
{
  "status": "sent",
  "access_code": "1401202607172287917600110010010000000022577533512",
  "no_authorization": "001-001-000000002",
  "xml_content": null,
  "sri_message": null,
  "is_final": false
}
```

### Campos del Mensaje

- `status`: Estado actual (`sent`, `authorized`, `rejected`).
- `access_code`: Clave de acceso generada/recuperada.
- `no_authorization`: Número secuencial del documento.
- `xml_content`: Contenido del XML firmado (disponible cuando pasa a `authorized`).
- `sri_message`: Errores o mensajes informativos devueltos por la API externa (disponible si hay errores).
- `is_final`: Indica si el proceso ha terminado y la conexión se cerrará (`true` para `authorized` o `rejected`).
