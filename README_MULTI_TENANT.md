# Sistema de Facturación Multi-Tenant (SaaS)

Este sistema ha sido reestructurado para soportar múltiples empresas (multi-tenant) en una arquitectura SaaS (Software as a Service).

## 🏗️ Arquitectura Multi-Tenant

### Modelo de Datos

El sistema ahora incluye una nueva entidad principal: **Company** (Empresa), que actúa como el contenedor para todos los datos de cada empresa cliente.

#### Nueva Estructura:

```
Company (Empresa)
├── Users (Usuarios)
├── Clients (Clientes)
├── Products (Productos)
├── Services (Servicios)
├── Invoices (Facturas)
└── ProductCategories (Categorías de Productos)
```

### Características Multi-Tenant

1. **Aislamiento de Datos**: Cada empresa tiene sus propios datos completamente aislados
2. **Configuración Independiente**: Cada empresa puede configurar sus propios impuestos, moneda, etc.
3. **Usuarios por Empresa**: Los usuarios pertenecen a una empresa específica
4. **Identificadores Únicos por Empresa**: Códigos, emails, usernames son únicos dentro de cada empresa

## 🚀 Instalación y Configuración

### 1. Configurar la Base de Datos

```bash
# Ejecutar migraciones
alembic upgrade head
```

### 2. Crear Datos de Prueba

```bash
# Ejecutar script de seed
python seed_multi_tenant.py
```

### 3. Iniciar el Servidor

```bash
uvicorn app.main:app --reload
```

## 📊 Datos de Prueba Creados

El script de seed crea 3 empresas de ejemplo con sus respectivos datos:

### Empresas Creadas:

1. **TechCorp Solutions** (techcorp)
   - Plan: Premium
   - Usuarios: admin, vendedor, contador
   - Productos: Software, Hardware, Accesorios

2. **Consultoría ABC** (consultoria-abc)
   - Plan: Basic
   - Usuarios: admin, vendedor, contador
   - Productos: Software, Hardware, Accesorios

3. **Servicios XYZ** (servicios-xyz)
   - Plan: Enterprise
   - Usuarios: admin, vendedor, contador
   - Productos: Software, Hardware, Accesorios

### Credenciales de Acceso:

Para cada empresa, puedes usar estas credenciales:

- **Admin**: `admin@{empresa}.com` / `admin123`
- **Vendedor**: `vendedor@{empresa}.com` / `vendedor123`
- **Contador**: `contador@{empresa}.com` / `contador123`

## 🔐 Autenticación y Autorización

### Tokens JWT

Los tokens JWT ahora incluyen el `company_id` para identificar a qué empresa pertenece el usuario:

```json
{
  "sub": "123",
  "email": "admin@techcorp.com",
  "role": "ADMIN",
  "company_id": 1
}
```

### Control de Acceso

- **Usuarios ADMIN**: Pueden acceder a todas las empresas (super admin)
- **Usuarios normales**: Solo pueden acceder a los datos de su empresa
- **Filtrado automático**: Todos los endpoints filtran automáticamente por `company_id`

## 📋 Endpoints Multi-Tenant

### Empresas (`/api/v1/companies`)

- `POST /` - Crear empresa (solo ADMIN)
- `GET /` - Listar empresas (ADMIN ve todas, otros solo su empresa)
- `GET /{company_id}` - Obtener empresa específica
- `GET /slug/{slug}` - Obtener empresa por slug
- `PUT /{company_id}` - Actualizar empresa
- `DELETE /{company_id}` - Eliminar empresa (soft delete)
- `POST /{company_id}/activate` - Activar empresa
- `POST /{company_id}/verify` - Verificar empresa
- `PUT /{company_id}/subscription` - Actualizar plan de suscripción
- `GET /search/` - Buscar empresas
- `GET /plan/{plan}` - Obtener empresas por plan

### Otros Endpoints

Todos los demás endpoints (`/users`, `/clients`, `/products`, etc.) ahora filtran automáticamente por `company_id` del usuario autenticado.

## 🏢 Gestión de Empresas

### Crear una Nueva Empresa

```bash
curl -X POST "http://localhost:8000/api/v1/companies/" \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mi Empresa",
    "slug": "mi-empresa",
    "ruc": "1234567890001",
    "address": "Dirección de la empresa",
    "phone": "+593 4 123 4567",
    "email": "info@miempresa.com",
    "iva_rate": 12,
    "currency": "USD"
  }'
```

### Configuración por Empresa

Cada empresa puede configurar:

- **Impuestos**: IVA, ICE, IRBPNR
- **Facturación**: Prefijo, secuencia, pie de página
- **Sistema**: Moneda, idioma, zona horaria
- **Reportes**: Logo, firma
- **Plan de Suscripción**: Basic, Premium, Enterprise

## 🔄 Migración de Datos Existentes

Si tienes datos existentes, la migración:

1. Crea una empresa por defecto
2. Asigna todos los datos existentes a esa empresa
3. Actualiza los índices para ser únicos por empresa
4. Agrega las relaciones `company_id` a todas las tablas

## 🛡️ Seguridad Multi-Tenant

### Validaciones Implementadas

1. **Filtrado automático**: Todos los queries incluyen `company_id`
2. **Validación de acceso**: Usuarios solo ven datos de su empresa
3. **Tokens seguros**: Incluyen `company_id` para validación
4. **Índices únicos por empresa**: Previenen duplicados dentro de cada empresa

### Ejemplo de Filtrado

```python
# Antes (single-tenant)
users = db.query(User).all()

# Ahora (multi-tenant)
users = db.query(User).filter(User.company_id == current_user.company_id).all()
```

## 📈 Escalabilidad

### Ventajas del Modelo Multi-Tenant

1. **Una sola aplicación**: Fácil mantenimiento
2. **Base de datos compartida**: Costos reducidos
3. **Configuración flexible**: Cada empresa personaliza su experiencia
4. **Escalabilidad horizontal**: Fácil agregar más empresas

### Consideraciones de Rendimiento

- Índices optimizados por `company_id`
- Filtrado automático en todos los queries
- Paginación para grandes volúmenes de datos

## 🧪 Testing Multi-Tenant

Para probar el sistema multi-tenant:

1. **Crear múltiples empresas** usando el endpoint `/companies`
2. **Crear usuarios** para cada empresa
3. **Verificar aislamiento** - usuarios de una empresa no ven datos de otra
4. **Probar configuraciones** - cada empresa puede tener diferentes configuraciones

## 📝 Notas Importantes

1. **Backup**: Siempre haz backup antes de ejecutar migraciones
2. **Testing**: Prueba en un entorno de desarrollo primero
3. **Monitoreo**: Monitorea el rendimiento con múltiples empresas
4. **Seguridad**: Revisa regularmente los logs de acceso

## 🆘 Soporte

Si encuentras problemas:

1. Verifica que las migraciones se ejecutaron correctamente
2. Confirma que el `company_id` está presente en todos los registros
3. Revisa los logs de la aplicación
4. Verifica que los índices únicos por empresa están funcionando
