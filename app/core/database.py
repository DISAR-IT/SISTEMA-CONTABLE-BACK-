from typing import Optional
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# Crear URL de base de datos async
# Para desarrollo, usar SQLite temporalmente
if settings.DATABASE_URL.startswith("sqlite"):
    # Para SQLite, usar aiosqlite
    DATABASE_URL = settings.DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")
else:
    # Para PostgreSQL, usar asyncpg
    DATABASE_URL = settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

# Crear engine async
engine = create_async_engine(
    DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    connect_args={
        "statement_cache_size": 0,
    } if not settings.DATABASE_URL.startswith("sqlite") else {
        "check_same_thread": False,
    }
)

# Crear sesión async
AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Base para modelos
Base = declarative_base()


# Dependency para obtener sesión de base de datos
async def get_db():
    """Obtener sesión de base de datos."""
    async with AsyncSessionLocal() as session:
        # Inicializar session.info si no existe
        if not hasattr(session, 'info') or session.info is None:
            session.info = {}
        
        try:
            yield session
        finally:
            await session.close()
