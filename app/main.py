from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import List, Optional

from app.core.config import settings
from app.core.database import engine, AsyncSessionLocal
from app.core.database import Base
from app.api.v1.api import api_router
from app.services.rbac_service import RBACService
from app.core import audit  # Importar listeners de auditoría
from sqlalchemy import text


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crear tablas automáticamente en modo DEBUG
    if settings.DEBUG:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    # Asegurar que el enum de PostgreSQL para movimientos tenga el valor 'ADJUSTMENT' (idempotente)
    try:
        if not settings.DATABASE_URL.startswith("sqlite"):
            ddl = """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_type t
                    JOIN pg_enum e ON t.oid = e.enumtypid
                    WHERE t.typname = 'stockmovementtype'
                      AND e.enumlabel = 'ADJUSTMENT'
                ) THEN
                    ALTER TYPE stockmovementtype ADD VALUE 'ADJUSTMENT';
                END IF;
            END
            $$;
            """
            async with engine.begin() as conn:
                await conn.execute(text(ddl))
    except Exception:
        # No bloquear el arranque por este ajuste defensivo; si falla, la migración de Alembic lo cubrirá
        pass
    # Sincronizar permisos desde rutas (idempotente) y semillas mínimas
    async with AsyncSessionLocal() as session:
        rbac = RBACService(session)
        # Sync permisos
        try:
            created_or_updated = 0
            for route in app.routes:
                methods: List[str] = getattr(route, "methods", []) or []
                path: Optional[str] = getattr(route, "path", None)
                if not path or not methods:
                    continue
                if path.startswith("/api/v1/auth") or path in ("/", "/health"):
                    continue
                tag = None
                try:
                    tag_list = getattr(route, "tags", []) or []
                    tag = tag_list[0] if tag_list else None
                except Exception:
                    tag = None
                for method in methods:
                    if method in {"HEAD", "OPTIONS"}:
                        continue
                    code = ":".join(filter(None, [tag or "api", method.upper(), path]))
                    name_str = f"{(tag or 'api').capitalize()} {method.upper()} {path}"
                    await rbac.upsert_permission(
                        code=code,
                        name=name_str,
                        description=name_str,
                        tag=tag,
                        method=method,
                        path=path,
                        is_system=True,
                    )
                    created_or_updated += 1
        except Exception:
            # No bloquear el arranque por sync de permisos
            pass
        # Semillas de roles del sistema (globales)
        try:
            for code, name in (
                ("ADMIN", "Administrador"),
                ("CONTADOR", "Contador"),
                ("VENDEDOR", "Vendedor"),
                ("USUARIO", "Usuario"),
            ):
                exists = await rbac.get_role_by_code(company_id=None, code=code)
                if not exists:
                    await rbac.create_role(company_id=None, code=code, name=name, description=f"Rol del sistema {name}", is_system=True)
        except Exception:
            pass
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción, especificar dominios específicos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware de contexto de empresa y punto de emisión
@app.middleware("http")
async def verify_company_context(request: Request, call_next):
    company_id = request.headers.get("X-Company-ID")
    emission_point_id = request.headers.get("X-Emission-Point-ID")
    # No forzamos siempre; algunos endpoints públicos no lo requieren.
    if company_id is not None:
        request.state.company_id = int(company_id) if company_id.isdigit() else company_id
    if emission_point_id is not None:
        request.state.emission_point_id = int(emission_point_id) if emission_point_id.isdigit() else emission_point_id
    response = await call_next(request)
    return response

# Incluir rutas de la API
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {
        "message": "Bienvenido a ContBill API",
        "version": settings.APP_VERSION,
        "docs": "/api/v1/docs",
        "redoc": "/api/v1/redoc"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
