# Documentación API de Proveedores (Suppliers) con Retenciones Múltiples

Esta documentación detalla los cambios recientes en el módulo de Proveedores, específicamente la capacidad de asignar múltiples tipos de retención a un proveedor.

## 1. Listar Proveedores (`GET /api/v1/suppliers/`)

Al listar proveedores, el campo `retention_percentage` ha sido eliminado y reemplazado por una lista de objetos `retention_types`.

**Respuesta de Ejemplo:**

```json
[
  {
    "id": 1,
    "identification": "1712345678001",
    "client_type": "PERSONA_JURIDICA",
    "full_name": "CORPORACION FAVORITA C.A.",
    "business_name": "SUPERMAXI",
    "address": "Av. General Enríquez",
    "email": "contacto@supermaxi.com",
    "is_taxpayer": true,
    "is_active": true,
    "created_at": "2023-10-27T10:00:00.000000",
    "retention_types": [
      {
        "id": 5,
        "name": "Retención IVA 30%",
        "type": "VAT",
        "percentage": 30.0,
        "sri_code": "3440",
        "company_id": 1,
        "created_at": "2023-01-01T00:00:00.000000"
      },
      {
        "id": 8,
        "name": "Retención Renta 1.75%",
        "type": "Income Tax",
        "percentage": 1.75,
        "sri_code": "312",
        "company_id": 1,
        "created_at": "2023-01-01T00:00:00.000000"
      }
    ]
  }
]
```

## 2. Obtener un Proveedor (`GET /api/v1/suppliers/{id}`)

La respuesta para un proveedor individual sigue la misma estructura, incluyendo el detalle completo de los tipos de retención asignados.

## 3. Crear Proveedor (`POST /api/v1/suppliers/`)

Para asignar retenciones al crear un proveedor, se debe enviar el campo `retention_type_ids` con una lista de IDs de los tipos de retención existentes en la tabla `retention_types`.

**Body del Request:**

```json
{
  "company_id": 1,
  "identification": "1790016919001",
  "client_type": "PERSONA_JURIDICA",
  "full_name": "TELECONET S.A.",
  "address": "Av. 10 de Agosto",
  "email": "facturacion@teleconet.net",
  "is_taxpayer": true,
  "retention_type_ids": [5, 8]
}
```

- `retention_type_ids`: Array de enteros (IDs). Es opcional. Si se envía, se crearán las relaciones en la base de datos automáticamente.

## 4. Actualizar Proveedor (`PUT /api/v1/suppliers/{id}`)

Para modificar las retenciones de un proveedor, se envía nuevamente la lista completa de IDs que debe tener el proveedor en `retention_type_ids`. Esta lista **reemplaza** la asignación anterior.

**Ejemplo 1: Agregar una nueva retención**
Si el proveedor tenía las retenciones `[5]` y queremos agregar la `8`:

```json
{
  "retention_type_ids": [5, 8]
}
```

**Ejemplo 2: Eliminar todas las retenciones**
Para quitar todas las retenciones asignadas:

```json
{
  "retention_type_ids": []
}
```

**Body Completo de Ejemplo:**

```json
{
  "address": "Nueva Dirección 123",
  "phone": "0991234567",
  "retention_type_ids": [1, 2, 5]
}
```

## Resumen de Campos Clave

| Campo                | Tipo           | Descripción                                                  |
| :------------------- | :------------- | :----------------------------------------------------------- |
| `retention_types`    | `List[Object]` | **Salida**. Lista completa de objetos de retención (en GET). |
| `retention_type_ids` | `List[int]`    | **Entrada**. Lista de IDs para asignar (en POST/PUT).        |

**Nota**: El antiguo campo `retention_percentage` ya no se utiliza y debe ser removido de las integraciones que lo usaban.
