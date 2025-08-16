# ContBill API - Sistema de Facturación y Contabilidad

Backend desarrollado en FastAPI con arquitectura limpia y escalable para un sistema de facturación y contabilidad empresarial.

## 🚀 Características

- **Autenticación JWT** con refresh tokens
- **Roles y permisos** (Admin, Vendedor, Contador, Usuario)
- **CRUD completo** para todos los módulos
- **Validación de cédula/RUC** ecuatoriano
- **Manejo de impuestos** (IVA, ICE, IRBPNR)
- **Gestión de stock** para productos
- **Facturación completa** con estados y métodos de pago
- **Documentación automática** con OpenAPI/Swagger
- **Arquitectura modular** siguiendo principios SOLID

## 📋 Módulos del Sistema

1. **👥 Usuarios** - Gestión de usuarios, roles y permisos
2. **🏢 Configuración** - Configuración de empresa e impuestos
3. **👤 Clientes** - CRUD de clientes con validación de identificación
4. **🔧 Servicios** - Gestión de servicios y tarifas
5. **📦 Productos** - Inventario con manejo de stock
6. **🧾 Facturación** - Creación y gestión de facturas

## 🛠️ Tecnologías Utilizadas

- **Python 3.9.6**
- **FastAPI** - Framework web moderno y rápido
- **SQLAlchemy** - ORM para base de datos
- **PostgreSQL** - Base de datos principal
- **Alembic** - Migraciones de base de datos
- **Pydantic** - Validación de datos
- **JWT** - Autenticación segura
- **Docker** - Containerización

## 📦 Instalación

### Prerrequisitos

- Python 3.9.6 o superior
- Docker y Docker Compose
- Git

### 1. Clonar el repositorio

```bash
git clone <url-del-repositorio>
cd contbill-backend
```

### 2. Configurar variables de entorno

```bash
# Copiar el archivo de ejemplo
cp env.example .env

# Editar las variables según tu configuración
nano .env
```

### 3. Ejecutar con Docker (Recomendado)

```bash
# Construir y levantar los servicios
docker-compose up --build

# Ejecutar en segundo plano
docker-compose up -d
```

### 4. Instalación local (Alternativa)

```bash
# Crear entorno virtual
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt

# Configurar base de datos PostgreSQL
# Crear base de datos: contbill_db
# Usuario: contbill_user
# Contraseña: contbill_password

# Ejecutar la aplicación
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 🗄️ Configuración de Base de Datos

### Con Docker (Automático)

La base de datos se configura automáticamente con Docker Compose.

### Manual

```sql
-- Crear base de datos
CREATE DATABASE contbill_db;

-- Crear usuario
CREATE USER contbill_user WITH PASSWORD 'contbill_password';

-- Asignar permisos
GRANT ALL PRIVILEGES ON DATABASE contbill_db TO contbill_user;
```

## 🌱 Datos Iniciales

Ejecutar el script de datos iniciales para crear usuarios de prueba:

```bash
# Con Docker
docker-compose exec backend python seed.py

# Local
python seed.py
```

### Credenciales de Prueba

| Rol | Email | Password |
|-----|-------|----------|
| Admin | admin@contbill.com | admin123 |
| Vendedor | vendedor@contbill.com | vendedor123 |
| Contador | contador@contbill.com | contador123 |
| Usuario | usuario@contbill.com | usuario123 |

## 📚 Documentación de la API

Una vez ejecutada la aplicación, acceder a:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/api/v1/openapi.json

## 🔐 Autenticación

### 1. Login

```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@contbill.com",
    "password": "admin123"
  }'
```

### 2. Usar Token

```bash
curl -X GET "http://localhost:8000/api/v1/users/me" \
  -H "Authorization: Bearer <tu-token-aqui>"
```

## 📁 Estructura del Proyecto

```
contbill-backend/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/          # Rutas de la API
│   │       └── api.py             # Router principal
│   ├── core/
│   │   ├── config.py              # Configuraciones
│   │   ├── database.py            # Configuración DB
│   │   ├── security.py            # JWT y seguridad
│   │   └── exceptions.py          # Excepciones personalizadas
│   ├── models/                    # Modelos SQLAlchemy
│   ├── schemas/                   # Esquemas Pydantic
│   ├── services/                  # Lógica de negocio
│   └── main.py                    # Aplicación principal
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── seed.py                        # Datos iniciales
└── README.md
```

## 🚀 Comandos Útiles

### Desarrollo

```bash
# Ejecutar en modo desarrollo
uvicorn app.main:app --reload

# Ejecutar tests
pytest

# Verificar tipos
mypy app/
```

### Docker

```bash
# Construir imagen
docker build -t contbill-backend .

# Ejecutar contenedor
docker run -p 8000:8000 contbill-backend

# Ver logs
docker-compose logs -f backend

# Ejecutar comando en contenedor
docker-compose exec backend python -c "print('Hello World')"
```

### Base de Datos

```bash
# Crear migración
alembic revision --autogenerate -m "descripción"

# Aplicar migraciones
alembic upgrade head

# Revertir migración
alembic downgrade -1
```

## 🔧 Configuración Avanzada

### Variables de Entorno

```env
# Base de datos
DATABASE_URL=postgresql://user:password@localhost:5432/db_name

# JWT
SECRET_KEY=your-super-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Servidor
DEBUG=True
HOST=0.0.0.0
PORT=8000
```

### Personalización

- **Roles**: Modificar `app/models/user.py`
- **Impuestos**: Configurar en `app/models/company_config.py`
- **Validaciones**: Editar esquemas en `app/schemas/`
- **Lógica de negocio**: Modificar servicios en `app/services/`

## 🧪 Testing

```bash
# Instalar dependencias de testing
pip install pytest pytest-asyncio httpx

# Ejecutar tests
pytest

# Con cobertura
pytest --cov=app
```

## 📊 Monitoreo y Logs

```bash
# Ver logs de la aplicación
docker-compose logs -f backend

# Ver logs de la base de datos
docker-compose logs -f postgres

# Estadísticas de contenedores
docker stats
```

## 🔒 Seguridad

- **JWT Tokens** con expiración configurable
- **Hashing de contraseñas** con bcrypt
- **Validación de entrada** con Pydantic
- **CORS configurado** para desarrollo
- **Roles y permisos** granulares

## 🤝 Contribución

1. Fork el proyecto
2. Crear rama feature (`git checkout -b feature/AmazingFeature`)
3. Commit cambios (`git commit -m 'Add AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abrir Pull Request

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo `LICENSE` para más detalles.

## 🆘 Soporte

Para soporte técnico o preguntas:

- Crear un issue en GitHub
- Contactar al equipo de desarrollo
- Revisar la documentación de la API

## 🔄 Actualizaciones

```bash
# Actualizar dependencias
pip install -r requirements.txt --upgrade

# Reconstruir Docker
docker-compose build --no-cache

# Actualizar base de datos
alembic upgrade head
```

---

**¡Disfruta usando ContBill API! 🎉**
