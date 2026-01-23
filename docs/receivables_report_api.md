# Documentación: API de Reporte de Cuentas por Cobrar

Esta API genera un reporte detallado de las cuentas por cobrar, agrupando las cuotas por documento (Factura o Nota de Venta) y proporcionando métricas clave para el análisis de cartera.

## Endpoint

`GET /api/v1/receivables/report`

## Filtros (Query Parameters)

| Parámetro           | Tipo                | Descripción                                                                                   | Por Defecto          |
| :------------------ | :------------------ | :-------------------------------------------------------------------------------------------- | :------------------- |
| `page`              | `int`               | Número de página para la paginación.                                                          | `1`                  |
| `size`              | `int`               | Cantidad de registros por página.                                                             | `10`                 |
| `search`            | `string`            | Búsqueda por nombre de cliente o número de documento.                                         | Ninguno              |
| `fecha_corte`       | `date` (YYYY-MM-DD) | Fecha de referencia para el cálculo de saldos y días de mora (basado en cuotas).              | Fecha actual         |
| `client_id`         | `int`               | ID opcional para filtrar el reporte por un cliente específico.                                | Todos los clientes   |
| `vendor_id`         | `int`               | ID opcional para filtrar el reporte por un vendedor específico.                               | Todos los vendedores |
| `issue_date_from`   | `date` (YYYY-MM-DD) | Filtra documentos emitidos desde esta fecha.                                                  | Ninguno              |
| `issue_date_to`     | `date` (YYYY-MM-DD) | Filtra documentos emitidos hasta esta fecha.                                                  | Ninguno              |
| `only_with_balance` | `bool`              | Si es `true`, el reporte solo incluirá documentos que tengan un saldo pendiente mayor a cero. | `false`              |
| `sort_by`           | `string`            | Campo por el cual ordenar (ej: `client_name`, `total_amount`, `remaining_balance`).           | `client_name`        |
| `sort_order`        | `string`            | Orden del ordenamiento (`asc` para ascendente, `desc` para descendente).                      | `asc`                |

## Estructura de los Datos (Response)

La API retorna una estructura de paginación estándar (`ListResponse`):

- `success`: `bool` indicando si la operación fue exitosa.
- `message`: Mensaje descriptivo.
- `data`: Lista de `items` (objetos `ReceivablesReportItem`).
- `total`: Cantidad total de registros encontrados.
- `page`: Página actual.
- `size`: Tamaño de la página solicitado.
- `pages`: Total de páginas calculadas.

Cada item en `data` contiene:

### Datos del Cliente

- `client_id`: ID interno del cliente.
- `identification`: RUC o Cédula del cliente.
- `client_name`: Nombre completo o razón social.
- `client_mobile`: Primer teléfono registrado.
- `client_email`: Primer correo registrado.

### Datos del Documento

- `document_id`: ID de la Factura o Nota de Venta.
- `document_type`: Tipo de documento (`FAC` para factura, `NV` para nota de venta).
- `document_number`: Número secuencial del documento.
- `credit_number`: Número de crédito asociado (solo para Facturas).
- `date_issue`: Fecha de emisión del documento.
- `date_due`: Fecha de vencimiento de la **última** cuota.

### Métricas Financieras

- `total_amount`: Valor total del documento (suma de todas sus cuotas).
- `paid_amount`: Valor ya abonado/cobrado.
- `remaining_balance`: Saldo pendiente actual.
- `installment_value`: Valor de la cuota (referencia de la primera cuota).
- `installments_count`: Número total de cuotas generadas para el documento.
- `collected_installments`: Número de cuotas que ya han sido pagadas totalmente.

### Estado de Mora

- `overdue_installments`: Número de cuotas vencidas a la `fecha_corte`.
- `overdue_days`: Días transcurridos desde el vencimiento de la cuota más antigua pendiente.

### Vendedor

- `vendor_id`: ID del vendedor asociado.
- `vendor_name`: Nombre completo del vendedor.

## Funcionamiento Lógico

1. **Agrupación**: La API consulta todas las cuotas de la compañía y las agrupa por su documento origen.
2. **Cálculo de Saldos**: Para cada grupo, suma los montos totales y los balances pendientes.
3. **Detección de Mora**: Una cuota se considera vencida si su `date_due` es menor a la `fecha_corte` y tiene `balance > 0`.
4. **Días de Mora**: Se calculan restando la `fecha_corte` de la `date_due` de la cuota vencida más antigua.
5. **Filtrado y Paginación**: Los filtros se aplican tanto a nivel de base de datos (cliente, fechas) como en memoria después de la agrupación (búsqueda global, vendedor, saldo). El resultado final se ordena por nombre de cliente y se pagina según los parámetros `page` y `size`.
