# ContBill API — Documentación Técnica

Backend de facturación, compras y contabilidad construido con FastAPI, SQLAlchemy y PostgreSQL. Incluye catálogo contable, tesorería, cuentas por cobrar/pagar, notas crédito/débito, nómina y activos fijos.

## 🚀 Características

- Autenticación JWT (access/refresh), roles y permisos (ADMIN, VENDEDOR, CONTADOR, USUARIO)
- Multi-empresa por encabezado `X-Company-ID`
- Facturación: productos/servicios, impuestos (IVA, ICE, IRBPNR), estados, autorización
- Compras: liquidaciones con actualización de stock
- Contabilidad: plan de cuentas, asientos y líneas, retenciones
- Tesorería: bancos y movimientos (INCOME/EXPENSE)
- Cuentas por Cobrar/Pagar (CxC/CxP) con pagos parciales/totales y asientos automáticos
- Nómina y activos fijos (depreciación)
- OpenAPI/Swagger y arquitectura modular con Pydantic v2

## 🧱 Arquitectura y flujo de request

- Entradas HTTP → `app/main.py` define CORS y middleware que inyecta `request.state.company_id` a partir del header `X-Company-ID` y opcional `X-Emission-Point-ID`.
- Ruteo API v1 → `app/api/v1/api.py` agrega routers por módulo.
- Dependencias → `app/api/deps.py` maneja autenticación JWT, autorización por rol y extracción de contexto de empresa vía `get_company_context`.
- Capa de servicios (`app/services/`) concentra reglas de negocio y usa SQLAlchemy asíncrono.
- Modelos SQLAlchemy en `app/models/`; esquemas Pydantic en `app/schemas/`.

Headers requeridos en el frontend:
- `Authorization: Bearer <token>`
- `X-Company-ID: <companyId>`
- `X-Emission-Point-ID: <opcional>`

## 📁 Estructura

```
injoe-contbill/
├── app/
│   ├── api/v1/endpoints/     # Endpoints por módulo
│   ├── core/                 # config, database, security, exceptions
│   ├── models/               # Modelos SQLAlchemy (ventas, compras, contabilidad, tesorería, etc.)
│   ├── schemas/              # Esquemas Pydantic v2
│   ├── services/             # Lógica de negocio por módulo
│   └── main.py               # App FastAPI, CORS y middleware
├── alembic/versions/         # Migraciones (001..025)
├── docker-compose.yml        # Postgres + backend
├── requirements.txt
├── env.example
└── README.md
```

## 🗃️ Modelos principales (resumen funcional)

- Ventas
  - `Invoice`, `InvoiceItem`, estados (`draft`, `authorized`, `rejected`, `paid`, `overdue`, `cancelled`), `PaymentMethod`
  - `SalesNote` (notas de venta), `CreditNote`, `DebitNote`
- Compras
  - `PurchaseSettlement`, `PurchaseSettlementItem`
- Contabilidad
  - `Account (ASSET/LIABILITY/EQUITY/INCOME/EXPENSE)`, `JournalEntry`, `JournalLine`, `Tax`, `Retention`
- Tesorería
  - `BankAccount (checking/savings)`, `CashMovement (income/expense)`
- CxC/CxP
  - `AccountReceivable`, `AccountReceivablePayment` (status `pending/partial/paid`)
  - `AccountPayable`, `AccountPayablePayment` (status `pending/partial/paid`)
- Otros
  - `Product`, `Service`, `Client`, `Supplier`, `Establishment`, `Company`, `CompanyConfig`
  - `Payroll`, `FixedAsset`

## 🔗 Integraciones automáticas clave

- Al crear una factura (`InvoiceService.create_invoice`):
  1) Descuenta stock (si aplica).
  2) Genera asiento contable de venta (Dr Clientes, Cr Ingresos, Cr IVA si aplica).
  3) Crea automáticamente CxC (`AccountReceivable`) con saldo = total.
- Al crear una liquidación de compra (`PurchaseSettlementService.create`):
  1) Aumenta stock (si aplica).
  2) Crea automáticamente CxP (`AccountPayable`) con saldo = total.
- Al registrar cobros/pagos en CxC/CxP:
  - CxC: asiento Dr Banco/Caja, Cr Clientes + movimiento tesorería INCOME.
  - CxP: asiento Dr Proveedores, Cr Banco/Caja + movimiento tesorería EXPENSE.

Requisitos de cuentas contables existentes por compañía (códigos sugeridos):
- CxC: `1.1.01.01` (Caja/Bancos), `1.1.02.01` (Clientes)
- CxP: `1.1.01.01` (Caja/Bancos), `2.1.02.01` (Proveedores)

## 🔐 Autenticación y autorización

- Login: `/api/v1/auth/login` → tokens JWT (access y refresh).
- En cada request: `Authorization: Bearer <token>` y `X-Company-ID`.
- Decoradores de rol: ADMIN, VENDEDOR, CONTADOR (ver `app/api/deps.py`).

## 📚 Convenciones de API

Respuestas de éxito con un dato:
```json
{ "success": true, "message": "Operación exitosa", "data": { /* objeto */ } }
```
Respuestas de éxito con lista paginada:
```json
{ "success": true, "message": "Operación exitosa", "data": [/* items */], "total": 123, "page": 1, "size": 10, "pages": 13 }
```
Errores:
```json
{ "detail": "Mensaje de error" }
```
Fechas: ISO (YYYY-MM-DD). Montos: decimales.

## 🧾 Endpoints relevantes (resumen)

- Facturas `/v1/invoices` (CRUD, estado, autorización, items)
- Liquidaciones de compra `/v1/purchase_settlements` (CRUD, estado, autorización)
- CxC `/v1/receivables`
  - GET `/v1/receivables?page&size&client_id&status` → lista paginada
  - GET `/v1/receivables/{id}` → detalle
  - POST `/v1/receivables` → crear CxC manual
  - PUT `/v1/receivables/{id}` → actualizar (vencimiento, status, moneda)
  - POST `/v1/receivables/payments` → registrar cobro
    - Body: `{ accounts_receivable_id, date, amount, payment_method, bank_account_id? }`
- CxP `/v1/payables`
  - GET `/v1/payables?page&size&supplier_id&status` → lista paginada
  - GET `/v1/payables/{id}` → detalle
  - POST `/v1/payables` → crear CxP manual
  - PUT `/v1/payables/{id}` → actualizar (vencimiento, status, moneda)
  - POST `/v1/payables/payments` → registrar pago
    - Body: `{ accounts_payable_id, date, amount, payment_method, bank_account_id? }`
- Tesorería `/v1/treasury` (cuentas bancarias y movimientos)
- Contabilidad `/v1/accounting` (plan de cuentas y asientos)
- Catálogos: clientes, proveedores, productos, servicios, ICE items, establecimientos, etc.

Notas:
- En CxC/CxP, al enviar `bank_account_id` se actualiza el saldo de la cuenta bancaria; si no se envía, el movimiento queda sin vincular saldo de banco.
- Estados CxC/CxP: `pending`, `partial`, `paid` (se actualizan por pagos/cobros).

## 🧩 Variables de entorno (`.env`)

Ejemplo principal (ver `env.example` para más):
```
DATABASE_URL=postgresql://contbill_user:contbill_password@localhost:5432/contbill_db
SECRET_KEY=your-super-secret-key-change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
DEBUG=True
HOST=0.0.0.0
PORT=8000
APP_NAME=ContBill API
APP_VERSION=1.0.0
APP_DESCRIPTION=Sistema de facturación y contabilidad
FIREBASE_BUCKET_NAME=
GOOGLE_APPLICATION_CREDENTIALS=
SECRET_CERT_KEY=
```

Por defecto en `app/core/config.py` si no hay `.env`:
- `DATABASE_URL=sqlite:///./contbill.db` (desarrollo)
- `PORT=8002` (puede cambiarse con `.env`)

## 🐳 Ejecución

Con Docker (recomendado):
```
docker-compose up --build
# o en segundo plano
docker-compose up -d
```

Local (alternativa):
```
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Rutas de documentación:
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI: `http://localhost:8000/api/v1/openapi.json`

## 🗄️ Base de datos y migraciones

Alembic:
```
alembic revision --autogenerate -m "mensaje"
alembic upgrade head
alembic downgrade -1
```

Migraciones relevantes:
- `019_create_accounting_module`: plan de cuentas, asientos, retenciones y `journal_id` en documentos.
- `020_add_treasury_payroll_fixed_assets`: bancos, movimientos, nómina, activos fijos.
- `025_create_cxc_cxp_modules`: CxC/CxP y pagos asociados.

## 🌱 Datos iniciales

```
python seed.py
# multi-empresa opcional
python seed_multi_tenant.py
```

## 🧪 Testing / Utilidades

```
pytest
pytest --cov=app
docker-compose logs -f backend
docker-compose logs -f postgres
```

## 🔒 Seguridad

- JWT con expiración configurable; hashing de contraseñas (bcrypt)
- Validación Pydantic, CORS para dev, control de roles/permiso por endpoint
- Requiere encabezado `X-Company-ID` para aislar datos por empresa

## 🔧 Ejemplos de uso (curl)

Login:
```
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@contbill.com","password":"admin123"}'
```

Cobro CxC:
```
curl -X POST "http://localhost:8000/api/v1/receivables/payments" \
  -H "Authorization: Bearer <token>" \
  -H "X-Company-ID: 1" \
  -H "Content-Type: application/json" \
  -d '{"accounts_receivable_id":1,"date":"2025-10-30","amount":60.0,"payment_method":"transfer","bank_account_id":22}'
```

Pago CxP:
```
curl -X POST "http://localhost:8000/api/v1/payables/payments" \
  -H "Authorization: Bearer <token>" \
  -H "X-Company-ID: 1" \
  -H "Content-Type: application/json" \
  -d '{"accounts_payable_id":3,"date":"2025-10-31","amount":150.0,"payment_method":"transfer","bank_account_id":22}'
```

## 🤝 Contribución

1) Crear rama feature → 2) Commit → 3) PR. Mantener estilo, pruebas y migraciones consistentes.

---

© ContBill API. Uso bajo licencia MIT.
