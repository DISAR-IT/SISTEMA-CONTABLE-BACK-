# Cambios en API de Compras (Purchases) - is_transit

Este documento detalla los cambios realizados en el modelo y API de Compras para permitir el manejo del estado "en tránsito" a nivel de ítem.

## Resumen del Cambio

La propiedad `is_transit` se ha movido de la cabecera de la compra (`Purchase`) al detalle de los ítems (`PurchaseItem`). Esto permite que una sola factura tenga productos que ingresan inmediatamente a bodega y otros que quedan en tránsito.

## 1. Crear Compra (`POST /api/v1/purchases/`)

Ahora, al crear una compra, el campo `is_transit` debe enviarse dentro de cada objeto de la lista `items` que corresponda.

**Body del Request (Ejemplo):**

```json
{
  "supplier_id": 1,
  "invoice_number": "001-001-000012345",
  "establishment_id": 1,
  "issue_date": "2023-11-01",
  "due_date": "2023-11-30",
  "items": [
    {
      "product_id": 10,
      "warehouse_id": 1,
      "description": "Producto recibido en bodega",
      "quantity": 100,
      "unit_price": 5.0,
      "subtotal": 500.0,
      "is_transit": false
    },
    {
      "product_id": 15,
      "warehouse_id": 1,
      "description": "Producto que viene en barco",
      "quantity": 50,
      "unit_price": 10.0,
      "subtotal": 500.0,
      "is_transit": true
    }
  ]
}
```

- `items[].is_transit`: Booleano (true/false). Valor por defecto es `false` si no se envía.

## 2. Actualizar Compra (`PUT /api/v1/purchases/{id}`)

Similar a la creación, para actualizar el estado de tránsito de un ítem, se debe enviar la propiedad dentro del ítem correspondiente.

**Body del Request (Ejemplo):**

```json
{
  "items": [
    {
      "id": 55,
      "is_transit": false
    }
  ]
}
```

(En este ejemplo, se actualiza el ítem con ID 55 para indicar que ya no está en tránsito).

## 3. Listar Compras (`GET /api/v1/purchases/`)

El filtro `is_transit` en la búsqueda ahora funciona de la siguiente manera:

- `?is_transit=true`: Devuelve todas las compras que **contengan al menos un ítem** marcado como en tránsito.
- `?is_transit=false`: Devuelve compras que no tengan items en tránsito (o que explícitamente tengan items marcados como false, dependiendo de la lógica de negocio requerida, actualmente filtra por coincidencia).

**Respuesta (Snapshot Item):**

```json
{
  "id": 1,
  "items": [
    {
      "id": 55,
      "product_id": 10,
      "is_transit": true,
      "...": "..."
    }
  ]
}
```

**Nota Importante**: La propiedad `is_transit` ya no existe en el objeto raíz de la respuesta de la compra.
