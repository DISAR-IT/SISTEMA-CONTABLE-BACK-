#!/usr/bin/env python3
"""
Script para eliminar todas las tablas de la base de datos
"""

import asyncio
from sqlalchemy import text
from app.core.database import engine, Base
from app.core.config import settings

# Importar todos los modelos para que se registren en Base.metadata
from app.models import (
    Company,
    User,
    Client,
    Seller,
    Supplier,
    Service,
    Product,
    ProductCategory,
    ProductStockMovement,
    Warehouse,
    ProductStock,
    Invoice,
    InvoiceItem,
    PaymentForm,
    PurchaseSettlement,
    PurchaseSettlementItem,
    CreditNote,
    CreditNoteItem,
    DebitNote,
    DebitNoteReason,
    CompanyConfig,
    Establishment,
    ICEItem,
    Account,
    JournalEntry,
    JournalLine,
    Tax,
    Retention,
    BankAccount,
    CashMovement,
    AccountReceivable,
    AccountReceivablePayment,
    AccountPayable,
    AccountPayablePayment,
    Employee,
    Payroll,
    PayrollDetail,
    FixedAsset,
    SalesNote,
    SalesNoteItem,
    Bank,
    ClientBankAccount,
    Category,
    CreditType,
    AuditLog,
    Permission,
    Role,
    RolePermission,
    UserRoleLink,
)


async def drop_all_tables():
    """Eliminar todas las tablas de la base de datos"""
    
    print("🗑️  Iniciando eliminación de todas las tablas...")
    
    async with engine.begin() as conn:
        # Para PostgreSQL, usar CASCADE para eliminar todo incluyendo foreign keys
        if not settings.DATABASE_URL.startswith("sqlite"):
            print("📊 Base de datos PostgreSQL detectada")
            try:
                # Obtener todas las tablas del esquema public
                result = await conn.execute(text("""
                    SELECT tablename 
                    FROM pg_tables 
                    WHERE schemaname = 'public'
                    ORDER BY tablename
                """))
                tables = [row[0] for row in result.fetchall()]
                
                if tables:
                    print(f"📋 Encontradas {len(tables)} tablas")
                    
                    # Eliminar todas las tablas usando CASCADE para manejar foreign keys
                    print("🗑️  Eliminando tablas (con CASCADE para manejar foreign keys)...")
                    for table in tables:
                        try:
                            # Usar CASCADE para eliminar dependencias automáticamente
                            await conn.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
                            print(f"   ✅ Tabla {table} eliminada")
                        except Exception as e:
                            print(f"   ⚠️  Error al eliminar tabla {table}: {e}")
                    
                    # También eliminar tipos enum si existen (opcional, para limpiar todo)
                    print("\n🔍 Limpiando tipos enum...")
                    try:
                        enum_result = await conn.execute(text("""
                            SELECT typname 
                            FROM pg_type 
                            WHERE typtype = 'e' 
                            AND typnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'public')
                        """))
                        enums = [row[0] for row in enum_result.fetchall()]
                        for enum_type in enums:
                            try:
                                await conn.execute(text(f'DROP TYPE IF EXISTS "{enum_type}" CASCADE'))
                                print(f"   ✅ Tipo enum {enum_type} eliminado")
                            except Exception as e:
                                print(f"   ⚠️  No se pudo eliminar enum {enum_type}: {e}")
                    except Exception as e:
                        print(f"   ℹ️  No se pudieron eliminar enums: {e}")
                    
                else:
                    print("✅ No se encontraron tablas para eliminar")
                    return
                    
            except Exception as e:
                print(f"⚠️  Error al obtener/eliminar tablas: {e}")
                print("🔄 Intentando método alternativo con metadata...")
                try:
                    await conn.run_sync(Base.metadata.drop_all)
                    print("✅ Tablas eliminadas usando metadata")
                except Exception as meta_error:
                    print(f"⚠️  Error con metadata: {meta_error}")
        else:
            # Para SQLite
            print("📊 Base de datos SQLite detectada")
            try:
                # Intentar primero con metadata
                await conn.run_sync(Base.metadata.drop_all)
                print("✅ Todas las tablas eliminadas usando metadata")
            except Exception as e:
                print(f"⚠️  Error con metadata: {e}")
                print("🔄 Intentando método directo...")
                try:
                    result = await conn.execute(text("""
                        SELECT name FROM sqlite_master 
                        WHERE type='table' AND name NOT LIKE 'sqlite_%'
                    """))
                    tables = [row[0] for row in result.fetchall()]
                    
                    if tables:
                        print(f"📋 Encontradas {len(tables)} tablas")
                        for table in tables:
                            try:
                                await conn.execute(text(f'DROP TABLE IF EXISTS "{table}"'))
                                print(f"   ✅ Tabla {table} eliminada")
                            except Exception as e:
                                print(f"   ⚠️  Error al eliminar tabla {table}: {e}")
                    else:
                        print("✅ No se encontraron tablas para eliminar")
                except Exception as e:
                    print(f"⚠️  Error en método alternativo SQLite: {e}")
    
    print("\n✅ Proceso completado!")
    print("💡 Puedes ejecutar las migraciones de Alembic para recrear las tablas")
    print("   Ejecuta: alembic upgrade head")


if __name__ == "__main__":
    print("=" * 60)
    print("⚠️  ADVERTENCIA: Este script eliminará TODAS las tablas")
    print("=" * 60)
    print(f"📊 Base de datos: {settings.DATABASE_URL}")
    
    respuesta = input("\n¿Estás seguro de que deseas continuar? (escribe 'SI' para confirmar): ")
    
    if respuesta.upper() == "SI":
        asyncio.run(drop_all_tables())
    else:
        print("❌ Operación cancelada")

