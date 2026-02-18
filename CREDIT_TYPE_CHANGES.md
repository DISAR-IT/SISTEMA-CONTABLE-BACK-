# Cambios en Tipos de Crédito (CreditType)

Se han realizado actualizaciones en el módulo de Tipos de Crédito para permitir la asignación de cuentas contables diferenciadas para ventas y compras.

## Resumen de Cambios

Se agregaron dos nuevas columnas opcionales al modelo `CreditType`:

- `sell_account_id`: Cuenta contable para transacciones de **Venta**.
- `buy_account_id`: Cuenta contable para transacciones de **Compra**.

## Cambios en Base de Datos

Se modificó la tabla `credit_types`:

1.  **Nuevas Columnas**:
    - `sell_account_id` (Integer, ForeignKey a `accounts.id`, Nullable).
    - `buy_account_id` (Integer, ForeignKey a `accounts.id`, Nullable).
2.  **Constraints**:
    - Se agregaron las restricciones de clave foránea `fk_credit_types_sell_account_id` y `fk_credit_types_buy_account_id`.

## Cambios en API (Schemas)

El endpoint de Tipos de Crédito ahora incluye información sobre las cuentas contables asociadas.

### Respuesta (`CreditTypeResponse`)

Se agregaron los siguientes campos a la respuesta:

- **Ventas**:
  - `sell_account_id`: ID de la cuenta.
  - `sell_account_code`: Código de la cuenta.
  - `sell_account_name`: Nombre de la cuenta.
- **Compras**:
  - `buy_account_id`: ID de la cuenta.
  - `buy_account_code`: Código de la cuenta.
  - `buy_account_name`: Nombre de la cuenta.

### Creación y Edición (`CreditTypeCreate` / `CreditTypeUpdate`)

- Se permite enviar los campos `sell_account_id` y `buy_account_id` para asignar o modificar las cuentas contables.

## Instrucciones de Actualización

Para aplicar estos cambios en una base de datos existente, ejecuta el script de migración:

```bash
python update_credit_type_accounts.py
```

Este script crea las nuevas columnas y las restricciones de clave foránea necesarias.
