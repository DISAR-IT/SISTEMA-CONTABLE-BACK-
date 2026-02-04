# API de Descargables

## Descripción

El módulo de descargables proporciona un API unificada para consultar y obtener listados paginados de diferentes tipos de documentos del sistema (facturas, notas de crédito, retenciones, compras, guías de remisión, notas de venta y notas de crédito de proveedores). Este endpoint está diseñado para facilitar la descarga y exportación de documentos con filtros flexibles.

**Nota importante**: Todos los documentos incluyen su array de **items** (líneas de detalle) en la respuesta. Esto incluye productos, servicios, retenciones aplicadas, etc., según el tipo de documento.

## Endpoint Principal

```
GET /api/v1/downloadables/
```

## Autenticación

El endpoint require:

- Token de autenticación válido (Bearer Token)
- Header `X-Company-ID` con el ID de la empresa
- Header `X-Establishment-ID` opcional para filtrar por punto de emisión

## Parámetros de Consulta

### Parámetros Obligatorios

| Parámetro       | Tipo   | Descripción                                                                    |
| --------------- | ------ | ------------------------------------------------------------------------------ |
| `document_type` | string | Tipo de documento a consultar. Ver [Tipos de Documentos](#tipos-de-documentos) |

### Parámetros Opcionales

| Parámetro   | Tipo    | Descripción                              | Por Defecto |
| ----------- | ------- | ---------------------------------------- | ----------- |
| `page`      | integer | Número de página (≥ 1)                   | 1           |
| `size`      | integer | Tamaño de página (1-100)                 | 10          |
| `date_from` | date    | Fecha inicial de emisión (YYYY-MM-DD)    | null        |
| `date_to`   | date    | Fecha final de emisión (YYYY-MM-DD)      | null        |
| `search`    | string  | Búsqueda por número de documento o notas | null        |

## Tipos de Documentos

### 1. Facturas (`invoices`)

Obtiene el listado de facturas.

**Campos Devueltos:**

- `id`: ID único de la factura
- `invoice_number`: Número de factura (formato: EEE-PPP-SSSSSSSSS)
- `client_name`: Nombre del cliente
- `issue_date`: Fecha de emisión
- `due_date`: Fecha de vencimiento
- `status`: Estado (draft, sent, authorized, rejected, paid, overdue, cancelled)
- `total_amount`: Monto total
- `access_code`: Código de acceso (49 dígitos)
- `no_authorization`: Número de autorización SRI
- `xml_content`: Contenido XML firmado
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=invoices&date_from=2024-01-01&date_to=2024-12-31&page=1&size=10" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 45 documentos de tipo invoices",
  "data": [
    {
      "id": 1,
      "invoice_number": "001-001-000000001",
      "client_name": "Juan Pérez",
      "issue_date": "2024-01-15",
      "due_date": "2024-02-15",
      "status": "authorized",
      "total_amount": "250.50",
      "access_code": "1501202401001234567890123456789012345678901234567",
      "no_authorization": "1234567890",
      "xml_content": "<?xml version=\"1.0\" encoding=\"UTF-8\"?>...",
      "created_at": "2024-01-15T10:30:00Z"
    }
  ],
  "total": 45,
  "page": 1,
  "size": 10,
  "pages": 5
}
```

### 2. Notas de Crédito (`credit_notes`)

Obtiene el listado de notas de crédito.

**Campos Devueltos:**

- `id`: ID único de la nota de crédito
- `credit_note_number`: Número de nota de crédito
- `document_type`: Tipo de documento origen ("invoice" o "sales_note")
- `issue_date`: Fecha de emisión
- `due_date`: Fecha de vencimiento
- `status`: Estado
- `total_amount`: Monto total
- `access_code`: Código de acceso
- `no_authorization`: Número de autorización
- `xml_content`: Contenido XML firmado
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=credit_notes&page=1&size=20" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 12 documentos de tipo credit_notes",
  "data": [
    {
      "id": 5,
      "credit_note_number": "001-001-000000005",
      "document_type": "invoice",
      "issue_date": "2024-01-20",
      "due_date": "2024-02-20",
      "status": "authorized",
      "total_amount": "50.00",
      "access_code": "2001202404001234567890123456789012345678901234567",
      "no_authorization": "9876543210",
      "xml_content": "<?xml version=\"1.0\" encoding=\"UTF-8\"?>...",
      "created_at": "2024-01-20T14:15:00Z"
    }
  ],
  "total": 12,
  "page": 1,
  "size": 20,
  "pages": 1
}
```

### 3. Retenciones (`retentions`)

Obtiene el listado de retenciones.

**Campos Devueltos:**

- `id`: ID único de la retención
- `supplier_name`: Nombre del proveedor
- `issue_date`: Fecha de emisión
- `status`: Estado (draft, sent, authorized, rejected)
- `subtotal`: Subtotal
- `taxable_total`: Total imponible
- `access_code`: Código de acceso
- `no_authorization`: Número de autorización
- `xml_content`: Contenido XML firmado
- `authorized_date`: Fecha de autorización
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=retentions&date_from=2024-06-01&date_to=2024-06-30" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 8 documentos de tipo retentions",
  "data": [
    {
      "id": 3,
      "supplier_name": "Distribuidora ABC S.A.",
      "issue_date": "2024-06-10",
      "status": "authorized",
      "subtotal": "1000.00",
      "taxable_total": "1120.00",
      "access_code": "1006202407001234567890123456789012345678901234567",
      "no_authorization": "1122334455",
      "xml_content": "<?xml version=\"1.0\" encoding=\"UTF-8\"?>...",
      "authorized_date": "2024-06-10T16:45:00Z",
      "created_at": "2024-06-10T15:30:00Z"
    }
  ],
  "total": 8,
  "page": 1,
  "size": 10,
  "pages": 1
}
```

### 4. Compras (`purchases`)

Obtiene el listado de compras.

**Campos Devueltos:**

- `id`: ID único de la compra
- `invoice_number`: Número de factura del proveedor
- `supplier_name`: Nombre del proveedor
- `issue_date`: Fecha de emisión
- `due_date`: Fecha de vencimiento
- `status`: Estado (draft, completed, cancelled)
- `total_amount`: Monto total
- `authorization_number`: Número de autorización
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=purchases&search=001-002" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 23 documentos de tipo purchases",
  "data": [
    {
      "id": 15,
      "invoice_number": "001-002-000000123",
      "supplier_name": "Proveedor XYZ Ltda.",
      "issue_date": "2024-03-05",
      "due_date": "2024-04-05",
      "status": "completed",
      "total_amount": "2500.00",
      "authorization_number": "1234567890123456789012345678901234567890",
      "created_at": "2024-03-05T09:20:00Z"
    }
  ],
  "total": 23,
  "page": 1,
  "size": 10,
  "pages": 3
}
```

### 5. Guías de Remisión (`referral_guides`)

Obtiene el listado de guías de remisión.

**Campos Devueltos:**

- `id`: ID único de la guía
- `sequential`: Número secuencial (formato: 001-001-000000001)
- `type`: Tipo de guía (TRANSFERENCIA, VENTA)
- `issue_date`: Fecha de emisión
- `start_date`: Fecha de inicio del traslado
- `end_date`: Fecha de fin del traslado
- `client_name`: Nombre del cliente (si aplica)
- `supplier_name`: Nombre del proveedor (si aplica)
- `status`: Estado (Procesado, Distribuido, Recibido)
- `sri_status`: Estado SRI (Pendiente, Autorizado, Anulado)
- `access_code`: Código de acceso
- `authorization_date`: Fecha de autorización
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=referral_guides&date_from=2024-05-01&date_to=2024-05-31" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 34 documentos de tipo referral_guides",
  "data": [
    {
      "id": 7,
      "sequential": "001-001-000000007",
      "type": "VENTA",
      "issue_date": "2024-05-15",
      "start_date": "2024-05-15",
      "end_date": "2024-05-15",
      "client_name": "María González",
      "supplier_name": null,
      "status": "Distribuido",
      "sri_status": "Autorizado",
      "access_code": "1505202406001234567890123456789012345678901234567",
      "authorization_date": "2024-05-15",
      "created_at": "2024-05-15T11:00:00Z"
    }
  ],
  "total": 34,
  "page": 1,
  "size": 10,
  "pages": 4
}
```

### 6. Notas de Venta (`sales_notes`)

Obtiene el listado de notas de venta.

**Campos Devueltos:**

- `id`: ID único de la nota de venta
- `sales_note_number`: Número de nota de venta
- `client_name`: Nombre del cliente
- `issue_date`: Fecha de emisión
- `due_date`: Fecha de vencimiento
- `status`: Estado (draft, sent, authorized, rejected, paid, overdue, cancelled)
- `total_amount`: Monto total
- `created_at`: Fecha de creación

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=sales_notes&page=2&size=15" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 67 documentos de tipo sales_notes",
  "data": [
    {
      "id": 25,
      "sales_note_number": "001-001-000000025",
      "client_name": "Carlos Rodríguez",
      "issue_date": "2024-02-10",
      "due_date": "2024-03-10",
      "status": "paid",
      "total_amount": "150.75",
      "created_at": "2024-02-10T13:45:00Z"
    }
  ],
  "total": 67,
  "page": 2,
  "size": 15,
  "pages": 5
}
```

### 7. Notas de Crédito de Proveedores (`supplier_credit_notes`)

Obtiene el listado de notas de crédito de proveedores.

**Campos Devueltos:**

- `id`: ID único de la nota de crédito
- `credit_note_number`: Número de nota de crédito del proveedor
- `document_type`: Tipo de documento origen ("purchase")
- `supplier_name`: Nombre del proveedor
- `issue_date`: Fecha de emisión
- `due_date`: Fecha de vencimiento
- `status`: Estado (draft, sent, authorized, rejected, paid, overdue, cancelled)
- `total_amount`: Monto total
- `authorization_number`: Número de autorización SRI (del proveedor)
- `access_code`: Código de acceso
- `no_authorization`: Número de autorización
- `xml_content`: Contenido XML firmado
- `created_at`: Fecha de creación
- `items`: Array de items de la nota de crédito

**Ejemplo de Request:**

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=supplier_credit_notes&page=1&size=20" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

**Ejemplo de Response:**

```json
{
  "success": true,
  "message": "Se encontraron 8 documentos de tipo supplier_credit_notes",
  "data": [
    {
      "id": 3,
      "credit_note_number": "001-001-000000003",
      "document_type": "purchase",
      "supplier_name": "Proveedor ABC S.A.",
      "issue_date": "2024-02-15",
      "due_date": "2024-03-15",
      "status": "authorized",
      "total_amount": "120.00",
      "authorization_number": "1234567890",
      "access_code": "1502202401001234567890123456789012345678901234567",
      "no_authorization": "9876543210",
      "xml_content": "<?xml version=\"1.0\" encoding=\"UTF-8\"?>...",
      "created_at": "2024-02-15T16:30:00Z",
      "items": [
        {
          "id": 1,
          "product_id": 10,
          "service_id": null,
          "description": "Devolución producto X",
          "quantity": "1.00",
          "unit_price": "100.00",
          "discount_percentage": "0.00",
          "subtotal": "100.00",
          "iva_amount": "12.00",
          "ice_amount": "0.00",
          "irbpnr_amount": "0.00",
          "total_amount": "112.00"
        }
      ]
    }
  ],
  "total": 8,
  "page": 1,
  "size": 20,
  "pages": 1
}
```

## Items (Líneas de Detalle)

Todos los documentos incluyen un array `items` con las líneas de detalle. La estructura de los items varía según el tipo de documento:

### Items de Facturas, Notas de Crédito, Compras, Notas de Venta y Notas de Crédito de Proveedores

```json
{
  "id": 1,
  "product_id": 5,
  "service_id": null,
  "description": "Producto ejemplo",
  "quantity": "2.00",
  "unit_price": "100.00",
  "discount_percentage": "0.00",
  "subtotal": "200.00",
  "iva_amount": "24.00",
  "ice_amount": "0.00",
  "irbpnr_amount": "0.00",
  "total_amount": "224.00"
}
```

**Nota para Compras**: Los items de compras incluyen adicionalmente el campo `is_transit` (boolean) que indica si el item está en tránsito.

### Items de Retenciones

```json
{
  "id": 1,
  "retention_type_id": 3,
  "tax_base": "1000.00",
  "percentage": "2.00",
  "retained_value": "20.00"
}
```

### Items de Guías de Remisión

```json
{
  "id": 1,
  "product_id": 10,
  "code": "PROD-001",
  "name": "Nombre del producto",
  "quantity": 5,
  "unit_measure": "UNI"
}
```

## Filtrado por Fechas

Los filtros `date_from` y `date_to` se aplican sobre la fecha de emisión del documento (`issue_date`).

**Ejemplos:**

```bash
# Documentos del mes de enero 2024
date_from=2024-01-01&date_to=2024-01-31

# Documentos desde inicio de año hasta hoy
date_from=2024-01-01

# Documentos hasta una fecha específica
date_to=2024-06-30
```

## Búsqueda de Texto

El parámetro `search` permite buscar documentos por:

- Número de documento (invoice_number, credit_note_number, sequential, etc.)
- Notas o comentarios del documento
- Código de acceso (para algunos tipos)

La búsqueda es case-insensitive y busca coincidencias parciales.

**Ejemplo:**

```bash
# Buscar documentos que contengan "001-002"
search=001-002

# Buscar por código de acceso
search=1501202401
```

## Paginación

La respuesta siempre incluye información de paginación:

```json
{
  "total": 100, // Total de registros que cumplen los filtros
  "page": 1, // Página actual
  "size": 10, // Tamaño de página solicitado
  "pages": 10 // Total de páginas disponibles
}
```

## Ordenamiento

Los documentos se ordenan automáticamente por:

1. Fecha de emisión (descendente - más recientes primero)
2. ID del documento (descendente)

## Códigos de Error

| Código | Descripción                                    |
| ------ | ---------------------------------------------- |
| 400    | Parámetros inválidos (ej: date_from > date_to) |
| 401    | No autenticado (token inválido o faltante)     |
| 403    | Sin permisos para acceder a los documentos     |
| 500    | Error interno del servidor                     |

**Ejemplo de Error:**

```json
{
  "detail": "La fecha inicial no puede ser mayor que la fecha final"
}
```

## Notas de Implementación

### Permisos

- El endpoint respeta los permisos configurados en el sistema RBAC
- Solo devuelve documentos de la empresa especificada en el header `X-Company-ID`
- Si se proporciona `X-Establishment-ID`, filtra adicionalmente por punto de emisión

### Rendimiento

- La paginación está limitada a un máximo de 100 registros por página
- Se recomienda usar filtros de fecha para reducir el volumen de datos
- Las consultas están optimizadas con índices en las columnas de filtrado

### Campos XML

- Los campos `xml_content` pueden ser muy largos
- Solo están disponibles para documentos que requieren firma electrónica
- Pueden ser `null` para documentos en estado borrador o no firmados

## Casos de Uso Comunes

### 1. Exportar todas las facturas del mes

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=invoices&date_from=2024-01-01&date_to=2024-01-31&size=100" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

### 2. Buscar un documento específico

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=invoices&search=001-001-000000123" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

### 3. Obtener todas las retenciones autorizadas

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=retentions&size=50" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123"
```

### 4. Listar guías de remisión de un punto de emisión específico

```bash
curl -X GET "http://localhost:8002/api/v1/downloadables/?document_type=referral_guides" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "X-Company-ID: 123" \
  -H "X-Establishment-ID: 5"
```

## Soporte

Para reportar problemas o solicitar nuevas funcionalidades, contacta al equipo de desarrollo.
