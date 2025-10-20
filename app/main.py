from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import engine
from app.core.database import Base
from app.api.v1.api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crear tablas automáticamente en modo DEBUG
    if settings.DEBUG:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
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
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
