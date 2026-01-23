# Guía de Integración: Módulo de Nómina

Esta guía detalla cómo integrar el módulo de nómina en el frontend, incluyendo la gestión de empleados, periodos, préstamos y la generación de roles de pago.

## Configuración Obligatoria (Headers)

Todas las peticiones deben incluir los siguientes headers para definir el contexto:

- `Authorization: Bearer <TOKEN>`
- `X-Company-Id: <ID_EMPRESA>` (Contexto de empresa)
- `X-Point-Emission-Id: <ID_PUNTO_EMISION>` (Opcional, usado para auto-asignar sucursales)

---

## 1. Gestión de Empleados (`/employees`)

El primer paso es registrar a los trabajadores.

- **Crear Empleado:** `POST /api/v1/payroll/employees`
- **Listar Empleados:** `GET /api/v1/payroll/employees?page=1&size=10&search=juan`

### JSON de Creación (Formulario de Empleado)

```json
{
  "first_name": "Maria",
  "last_name": "López",
  "identification": "0912345678",
  "position": "Analista de Sistemas",
  "salary": 1500.0, // Sueldo contractual
  "salary_iees": 1200.0, // Sueldo para aportación IESS (opcional)
  "start_date": "2024-01-15",
  "bank_name": "Banco Guayaquil",
  "account_number": "12345678",
  "account_type": "Ahorros", // Corriente / Ahorros
  "contract_type": "Indefinido",
  "iess_contribution": true, // Si aporta al IESS
  "work_hours": 8,
  "utilities": true, // Si participa en utilidades
  "fourteenth_salary": true, // Si desea acumular décimo cuarto
  "thirteenth_salary": true // Si desea acumular décimo tercero
}
```

---

## 2. Configuración de Periodos de Nómina (`/periods`)

Antes de generar roles, se debe abrir un periodo (ej. Enero 2026).

- **Crear Periodo:** `POST /api/v1/payroll/periods`
- **Listar Periodos:** `GET /api/v1/payroll/periods`

### JSON de Creación

```json
{
  "month": 1, // 1-12
  "year": 2026,
  "start_date": "2026-01-01",
  "end_date": "2026-01-31",
  "status": "draft" // draft, calculated, approved, paid
}
```

---

## 3. Registro de Obligaciones / Préstamos (`/obligations`)

Si un empleado tiene un préstamo que debe descontarse en el rol de pago, se registra aquí.

- **Crear Obligación:** `POST /api/v1/payroll/obligations`

### JSON de Creación

```json
{
  "employee_id": 5, // ID del empleado obtenido de /employees
  "type": "Préstamo de Empresa", // Nombre de la obligación
  "total_amount": 500.0,
  "balance": 500.0, // Saldo inicial igual al total
  "installments_number": 5, // Número de cuotas
  "installment_value": 100.0, // Valor a descontar cada mes
  "start_date": "2026-01-01",
  "observation": "Préstamo para salud"
}
```

---

- **Generar Rol (Individual):** `POST /api/v1/payroll/payrolls`
- **Generación Masiva:** `POST /api/v1/payroll/payrolls/bulk`
- **Listar Nóminas:** `GET /api/v1/payroll/payrolls`
  - Filtros: `period_id`, `employee_id`, `start_date`, `end_date`
  - Respuesta incluye: `employee_name`, `period_month`, `period_year`
- **Preparación Masiva (Cálculos):** `GET /api/v1/payroll/payrolls/prepare-bulk?period_id={period_id}`

### Preparación para Carga Masiva (Recomendado)

Antes de enviar el JSON de creación masiva, puedes obtener una lista de todos los empleados con sus cálculos sugeridos (Sueldo, IESS, Préstamos, etc.) usando el endpoint de preparación.

**Respuesta Exitosa:**

```json
{
  "data": {
    "employees": [
      {
        "employee_id": 5,
        "first_name": "Gabriel",
        "last_name": "Tates",
        "identification": "1722879179",
        "salary": 800.0,
        "salary_iees": 500.15,
        "hourly_value": 3.33,
        "daily_value": 26.67,
        "days_worked": 30,
        "suggested_details": [
          {
            "type": "income",
            "code": "SUELDO",
            "description": "Sueldo Mensual",
            "value": 800.0,
            "total": 800.0
          },
          {
            "type": "deduction",
            "code": "IESS",
            "description": "Aporte IESS 9.45%",
            "value": 47.26,
            "total": 47.26
          }
        ]
      }
    ]
  }
}
```

### JSON de Creación (Individual)

```json
{
  "payroll_period_id": 1,
  "employee_id": 5,
  "status": "draft",
  "details": [ ... ]
}
```

### JSON de Creación (Masiva)

Se envía un solo periodo y una lista de empleados con sus respectivos rubros.

```json
{
  "payroll_period_id": 1,
  "point_emission_id": null, // Opcional
  "items": [
    {
      "employee_id": 5,
      "status": "draft",
      "details": [
        {
          "type": "income",
          "code": "SUELDO",
          "description": "Sueldo Mensual",
          "value": 1500.0,
          "total": 1500.0
        }
      ]
    },
    {
      "employee_id": 6,
      "status": "draft",
      "details": [
        {
          "type": "income",
          "code": "SUELDO",
          "description": "Sueldo Mensual",
          "value": 1200.0,
          "total": 1200.0
        }
      ]
    }
  ]
}
```

### Acciones Post-Creación

- **Contabilizar:** `POST /api/v1/payroll/payrolls/{id}/post`
  - Esto genera automáticamente el asiento contable en el diario general.

---

## Resumen de Flujo para el Programador Frontend

1. **Dashboard:** Mostrar resumen de empleados activos.
2. **Setup:** Crear el periodo del mes actual si no existe.
3. **Módulo Préstamos:** Crear obligaciones si el empleado pide dinero.
4. **Módulo Nómina:**
   - Listar empleados del periodo.
   - Botón "Generar Rol" -> Abre modal con formulario de rubros (`details`).
   - Guardar -> Envía el JSON anterior.
   - Listar -> `GET /api/v1/payroll/payrolls?period_id=1` para ver todos los roles del mes.
   - Botón "Cerrar Nómina/Post" -> Genera contabilidad.
