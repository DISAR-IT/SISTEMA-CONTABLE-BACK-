# Cambios en Cuentas Bancarias (BankAccount)

Se han realizado actualizaciones en el módulo de Tesorería (Treasury) para permitir la asignación de una cuenta contable a cada cuenta bancaria.

## Resumen de Cambios

Se agregó la columna `account_id` al modelo `BankAccount`, lo que permite relacionar cada cuenta bancaria con una cuenta contable específica.

## Cambios en Base de Datos

Se modificó la tabla `bank_accounts`:

1.  **Nueva Columna**:
    - `account_id` (Integer, ForeignKey a `accounts.id`, Nullable).
2.  **Constraint**:
    - Se agregó la restricción de clave foránea `fk_bank_accounts_account_id`.

## Cambios en API (Schemas)

El endpoint de Cuentas Bancarias ahora incluye información sobre la cuenta contable asociada.

### Respuesta (`BankAccountResponse`)

Se agregaron los siguientes campos a la respuesta:

- `account_id`: ID de la cuenta contable.
- `account_code`: Código de la cuenta contable.
- `account_name`: Nombre de la cuenta contable.

### Creación y Edición (`BankAccountCreate` / `BankAccountUpdate`)

- Se permite enviar el campo `account_id` para asignar o modificar la cuenta contable.

## Instrucciones de Actualización

Para aplicar estos cambios en una base de datos existente, ejecuta el script de migración:

```bash
python update_bank_account_schema.py
```

Este script crea la nueva columna y la restricción de clave foránea necesaria.
