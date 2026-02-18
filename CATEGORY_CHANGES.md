# Cambios en Categorías (Category)

Se han realizado actualizaciones en el módulo de Categorías para permitir la asignación de una cuenta contable a cada categoría.

## Resumen de Cambios

Se agregó la columna `account_id` al modelo `Category`, lo que permite relacionar cada categoría con una cuenta contable específica.

## Cambios en Base de Datos

Se modificó la tabla `categories`:

1.  **Nueva Columna**:
    - `account_id` (Integer, ForeignKey a `accounts.id`, Nullable).
2.  **Constraint**:
    - Se agregó la restricción de clave foránea `fk_categories_account_id`.

## Cambios en API (Schemas)

El endpoint de Categorías ahora incluye información sobre la cuenta contable asociada.

### Respuesta (`CategoryResponse`)

Se agregaron los siguientes campos a la respuesta:

- `account_id`: ID de la cuenta contable.
- `account_code`: Código de la cuenta contable.
- `account_name`: Nombre de la cuenta contable.

### Creación y Edición (`CategoryCreate` / `CategoryUpdate`)

- Se permite enviar el campo `account_id` para asignar o modificar la cuenta contable de una categoría.

## Instrucciones de Actualización

Para aplicar estos cambios en una base de datos existente, ejecuta el script de migración:

```bash
python update_category_account.py
```

Este script:

1.  Verifica y crea la columna `account_id` si no existe.
2.  Agrega la restricción de clave foránea hacia la tabla `accounts`.
