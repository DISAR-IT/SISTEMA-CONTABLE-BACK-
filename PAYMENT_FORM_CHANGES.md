# Cambios en Formas de Pago (PaymentForm)

Se realizaron cambios importantes en la estructura de datos y API para `PaymentForm` (Formas de Pago) para permitir asignar cuentas contables diferenciadas para ventas y compras.

## Resumen de Cambios

La columna `account_id` fue eliminada y reemplazada por dos nuevas columnas:

- `sell_account_id`: Cuenta contable utilizada para transacciones de **Venta**.
- `buy_account_id`: Cuenta contable utilizada para transacciones de **Compra**.

Esto permite una configuración más flexible donde una forma de pago puede tener cuentas diferentes según el tipo de operación.

## Cambios en Base de Datos

Se modificó la tabla `payment_forms`:

1.  **Nuevas Columnas**:
    - `sell_account_id` (Integer, ForeignKey a `accounts.id`, Nullable)
    - `buy_account_id` (Integer, ForeignKey a `accounts.id`, Nullable)
2.  **Migración de Datos**:
    - El valor existente en `account_id` se copió tanto a `sell_account_id` como a `buy_account_id` para mantener la compatibilidad.
3.  **Limpieza**:
    - Se eliminó la columna `account_id` y su restricción de clave foránea.

## Cambios en API (Schemas)

El endpoint de Formas de Pago ahora devuelve y acepta los nuevos campos.

### Respuesta (`PaymentFormResponse`)

El campo `account_id`, `account_name` y `account_code` **ya no existen**. Fueron reemplazados por:

- **Ventas**:
  - `sell_account_id`: ID de la cuenta.
  - `sell_account_name`: Nombre de la cuenta.
  - `sell_account_code`: Código de la cuenta.
- **Compras**:
  - `buy_account_id`: ID de la cuenta.
  - `buy_account_name`: Nombre de la cuenta.
  - `buy_account_code`: Código de la cuenta.

### Creación y Edición (`PaymentFormCreate` / `PaymentFormUpdate`)

- Se debe enviar `sell_account_id` y/o `buy_account_id` en lugar de `account_id`.

## Instrucciones de Actualización

Si ya tienes una base de datos con datos, debes ejecutar el script de migración para actualizar la estructura sin perder la configuración existente:

```bash
python update_payment_form_accounts.py
```

Este script:

1.  Crea las columnas `sell_account_id` y `buy_account_id`.
2.  Copia los datos de la antigua `account_id` a las nuevas columnas.
3.  Elimina la columna obsoleta `account_id`.
