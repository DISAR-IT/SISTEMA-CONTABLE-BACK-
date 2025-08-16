#!/usr/bin/env python3
"""
Script para crear datos iniciales de prueba en la base de datos.
Ejecutar después de crear las tablas.
"""

import asyncio
import sys
import os
from datetime import date, datetime
from decimal import Decimal

# Agregar el directorio raíz al path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.database import AsyncSessionLocal, engine
from app.core.security import get_password_hash
from app.models import (
    User, UserRole, 
    CompanyConfig, 
    Client, ClientType,
    Service, ServiceCategory,
    Product, ProductCategory,
    Invoice, InvoiceItem, InvoiceStatus, PaymentMethod
)
from sqlalchemy import text


async def create_initial_data():
    """Crear datos iniciales de prueba"""
    async with AsyncSessionLocal() as db:
        print("🌱 Creando datos iniciales...")
        
        # 1. Crear configuración de empresa
        print("📋 Creando configuración de empresa...")
        company_config = CompanyConfig(
            company_name="Empresa Demo S.A.",
            ruc="1791234567001",
            address="Av. Principal 123, Guayaquil, Ecuador",
            phone="+593 4 123 4567",
            email="info@empresademo.com",
            website="www.empresademo.com",
            iva_rate=Decimal("12.00"),
            ice_rate=Decimal("0.00"),
            irbpnr_rate=Decimal("0.00"),
            invoice_prefix="001",
            invoice_sequence=1,
            invoice_footer="Gracias por su preferencia",
            currency="USD",
            language="es",
            timezone="America/Guayaquil"
        )
        db.add(company_config)
        await db.commit()
        print("✅ Configuración de empresa creada")
        
        # 2. Crear usuarios de prueba
        print("👥 Creando usuarios de prueba...")
        users_data = [
            {
                "email": "admin@contbill.com",
                "username": "admin",
                "full_name": "Administrador del Sistema",
                "password": "admin123",
                "role": UserRole.ADMIN,
                "is_verified": True
            },
            {
                "email": "vendedor@contbill.com",
                "username": "vendedor",
                "full_name": "Vendedor Demo",
                "password": "vendedor123",
                "role": UserRole.VENDEDOR,
                "is_verified": True
            },
            {
                "email": "contador@contbill.com",
                "username": "contador",
                "full_name": "Contador Demo",
                "password": "contador123",
                "role": UserRole.CONTADOR,
                "is_verified": True
            },
            {
                "email": "usuario@contbill.com",
                "username": "usuario",
                "full_name": "Usuario Demo",
                "password": "usuario123",
                "role": UserRole.USUARIO,
                "is_verified": True
            }
        ]
        
        for user_data in users_data:
            user = User(
                email=user_data["email"],
                username=user_data["username"],
                full_name=user_data["full_name"],
                hashed_password=get_password_hash(user_data["password"]),
                role=user_data["role"],
                is_verified=user_data["is_verified"]
            )
            db.add(user)
        
        await db.commit()
        print("✅ Usuarios de prueba creados")
        
        # 3. Crear categorías de productos
        print("📦 Creando categorías de productos...")
        categories_data = [
            {"name": "Electrónicos", "description": "Productos electrónicos y tecnología"},
            {"name": "Ropa", "description": "Vestimenta y accesorios"},
            {"name": "Hogar", "description": "Artículos para el hogar"},
            {"name": "Deportes", "description": "Artículos deportivos"},
            {"name": "Libros", "description": "Libros y material educativo"}
        ]
        
        categories = []
        for cat_data in categories_data:
            category = ProductCategory(
                name=cat_data["name"],
                description=cat_data["description"]
            )
            db.add(category)
            categories.append(category)
        
        await db.commit()
        print("✅ Categorías de productos creadas")
        
        # 4. Crear productos de prueba
        print("🛍️ Creando productos de prueba...")
        products_data = [
            {
                "code": "PROD001",
                "barcode": "1234567890123",
                "name": "Laptop HP Pavilion",
                "description": "Laptop HP Pavilion 15 pulgadas, Intel i5, 8GB RAM",
                "category_id": 1,  # Electrónicos
                "unit_price": Decimal("899.99"),
                "cost_price": Decimal("650.00"),
                "stock_quantity": 10,
                "min_stock": 2,
                "unit_measure": "UN"
            },
            {
                "code": "PROD002",
                "barcode": "1234567890124",
                "name": "Camiseta Deportiva",
                "description": "Camiseta deportiva de algodón, talla M",
                "category_id": 2,  # Ropa
                "unit_price": Decimal("25.99"),
                "cost_price": Decimal("15.00"),
                "stock_quantity": 50,
                "min_stock": 10,
                "unit_measure": "UN"
            },
            {
                "code": "PROD003",
                "barcode": "1234567890125",
                "name": "Silla de Oficina",
                "description": "Silla ergonómica para oficina, color negro",
                "category_id": 3,  # Hogar
                "unit_price": Decimal("199.99"),
                "cost_price": Decimal("120.00"),
                "stock_quantity": 15,
                "min_stock": 3,
                "unit_measure": "UN"
            }
        ]
        
        for prod_data in products_data:
            product = Product(
                code=prod_data["code"],
                barcode=prod_data["barcode"],
                name=prod_data["name"],
                description=prod_data["description"],
                category_id=prod_data["category_id"],
                unit_price=prod_data["unit_price"],
                cost_price=prod_data["cost_price"],
                stock_quantity=prod_data["stock_quantity"],
                min_stock=prod_data["min_stock"],
                unit_measure=prod_data["unit_measure"]
            )
            db.add(product)
        
        await db.commit()
        print("✅ Productos de prueba creados")
        
        # 5. Crear servicios de prueba
        print("🔧 Creando servicios de prueba...")
        services_data = [
            {
                "code": "SERV001",
                "name": "Consultoría IT",
                "description": "Servicio de consultoría en tecnologías de información",
                "category": ServiceCategory.CONSULTORIA,
                "unit_price": Decimal("75.00")
            },
            {
                "code": "SERV002",
                "name": "Desarrollo Web",
                "description": "Desarrollo de aplicaciones web personalizadas",
                "category": ServiceCategory.DESARROLLO,
                "unit_price": Decimal("50.00")
            },
            {
                "code": "SERV003",
                "name": "Mantenimiento de Sistemas",
                "description": "Mantenimiento preventivo y correctivo de sistemas",
                "category": ServiceCategory.MANTENIMIENTO,
                "unit_price": Decimal("35.00")
            }
        ]
        
        for serv_data in services_data:
            service = Service(
                code=serv_data["code"],
                name=serv_data["name"],
                description=serv_data["description"],
                category=serv_data["category"],
                unit_price=serv_data["unit_price"]
            )
            db.add(service)
        
        await db.commit()
        print("✅ Servicios de prueba creados")
        
        # 6. Crear clientes de prueba
        print("👤 Creando clientes de prueba...")
        clients_data = [
            {
                "identification": "0912345678",
                "client_type": ClientType.PERSONA_NATURAL,
                "full_name": "Juan Pérez González",
                "address": "Av. 9 de Octubre 123, Guayaquil",
                "phone": "+593 99 123 4567",
                "email": "juan.perez@email.com",
                "is_taxpayer": True,
                "retention_percentage": 0
            },
            {
                "identification": "1798765432001",
                "client_type": ClientType.PERSONA_JURIDICA,
                "full_name": "María Rodríguez",
                "business_name": "Empresa ABC S.A.",
                "address": "Av. Francisco de Orellana 456, Guayaquil",
                "phone": "+593 4 234 5678",
                "email": "contacto@empresaabc.com",
                "is_taxpayer": True,
                "retention_percentage": 0
            },
            {
                "identification": "0987654321",
                "client_type": ClientType.PERSONA_NATURAL,
                "full_name": "Carlos López Mendoza",
                "address": "Calle 10 de Agosto 789, Quito",
                "phone": "+593 98 765 4321",
                "email": "carlos.lopez@email.com",
                "is_taxpayer": False,
                "retention_percentage": 0
            }
        ]
        
        for client_data in clients_data:
            client = Client(
                identification=client_data["identification"],
                client_type=client_data["client_type"],
                full_name=client_data["full_name"],
                business_name=client_data.get("business_name"),
                address=client_data["address"],
                phone=client_data["phone"],
                email=client_data["email"],
                is_taxpayer=client_data["is_taxpayer"],
                retention_percentage=client_data["retention_percentage"]
            )
            db.add(client)
        
        await db.commit()
        print("✅ Clientes de prueba creados")
        
        # 7. Crear factura de ejemplo
        print("🧾 Creando factura de ejemplo...")
        
        # Obtener usuario vendedor y cliente
        vendedor = await db.execute(
            text("SELECT id FROM users WHERE username = 'vendedor'")
        )
        vendedor_id = vendedor.scalar()
        
        cliente = await db.execute(
            text("SELECT id FROM clients WHERE identification = '0912345678'")
        )
        cliente_id = cliente.scalar()
        
        # Crear factura
        invoice = Invoice(
            invoice_number="001-001-000000001",
            client_id=cliente_id,
            created_by_user_id=vendedor_id,
            issue_date=date.today(),
            due_date=date.today(),
            subtotal=Decimal("925.98"),
            iva_amount=Decimal("111.12"),
            ice_amount=Decimal("0.00"),
            irbpnr_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            total_amount=Decimal("1037.10"),
            status=InvoiceStatus.ISSUED,
            payment_method=PaymentMethod.TRANSFER,
            notes="Factura de ejemplo para demostración"
        )
        db.add(invoice)
        await db.commit()
        
        # Crear items de la factura
        items_data = [
            {
                "invoice_id": invoice.id,
                "product_id": 1,  # Laptop
                "description": "Laptop HP Pavilion 15 pulgadas, Intel i5, 8GB RAM",
                "quantity": Decimal("1"),
                "unit_price": Decimal("899.99"),
                "discount_percentage": Decimal("0.00"),
                "subtotal": Decimal("899.99"),
                "iva_amount": Decimal("108.00"),
                "ice_amount": Decimal("0.00"),
                "irbpnr_amount": Decimal("0.00"),
                "total_amount": Decimal("1007.99")
            },
            {
                "invoice_id": invoice.id,
                "service_id": 1,  # Consultoría IT
                "description": "Servicio de consultoría en tecnologías de información",
                "quantity": Decimal("2"),
                "unit_price": Decimal("75.00"),
                "discount_percentage": Decimal("0.00"),
                "subtotal": Decimal("150.00"),
                "iva_amount": Decimal("18.00"),
                "ice_amount": Decimal("0.00"),
                "irbpnr_amount": Decimal("0.00"),
                "total_amount": Decimal("168.00")
            }
        ]
        
        for item_data in items_data:
            item = InvoiceItem(
                invoice_id=item_data["invoice_id"],
                product_id=item_data.get("product_id"),
                service_id=item_data.get("service_id"),
                description=item_data["description"],
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                discount_percentage=item_data["discount_percentage"],
                subtotal=item_data["subtotal"],
                iva_amount=item_data["iva_amount"],
                ice_amount=item_data["ice_amount"],
                irbpnr_amount=item_data["irbpnr_amount"],
                total_amount=item_data["total_amount"]
            )
            db.add(item)
        
        await db.commit()
        print("✅ Factura de ejemplo creada")
        
        print("\n🎉 ¡Datos iniciales creados exitosamente!")
        print("\n📋 Credenciales de acceso:")
        print("=" * 50)
        print("👤 Admin:")
        print("   Email: admin@contbill.com")
        print("   Password: admin123")
        print("\n👤 Vendedor:")
        print("   Email: vendedor@contbill.com")
        print("   Password: vendedor123")
        print("\n👤 Contador:")
        print("   Email: contador@contbill.com")
        print("   Password: contador123")
        print("\n👤 Usuario:")
        print("   Email: usuario@contbill.com")
        print("   Password: usuario123")
        print("=" * 50)


if __name__ == "__main__":
    print("🚀 Iniciando creación de datos iniciales...")
    asyncio.run(create_initial_data())
