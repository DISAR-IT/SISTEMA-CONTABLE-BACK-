#!/usr/bin/env python3
"""
Script para crear datos iniciales de prueba con soporte multi-tenant
"""

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models import Company, User, UserRole, Client, ClientType, ProductCategory, Product, Service, ServiceCategory, TaxType
from app.core.security import get_password_hash
from datetime import datetime


async def create_sample_data():
    """Crear datos de muestra para múltiples empresas"""
    
    async with AsyncSessionLocal() as session:
        # Crear empresas de ejemplo
        companies = [
            Company(
                name="TechCorp Solutions",
                slug="techcorp",
                ruc="1234567890001",
                address="Av. Principal 123, Guayaquil",
                phone="+593 4 123 4567",
                email="info@techcorp.com",
                website="https://techcorp.com",
                iva_rate=12,
                ice_rate=0,
                irbpnr_rate=0,
                invoice_prefix="TECH",
                invoice_sequence=1,
                currency="USD",
                language="es",
                timezone="America/Guayaquil",
                is_active=True,
                is_verified=True,
                subscription_plan="premium"
            ),
            Company(
                name="Consultoría ABC",
                slug="consultoria-abc",
                ruc="9876543210001",
                address="Calle Comercial 456, Quito",
                phone="+593 2 987 6543",
                email="contacto@consultoriaabc.com",
                website="https://consultoriaabc.com",
                iva_rate=12,
                ice_rate=0,
                irbpnr_rate=0,
                invoice_prefix="ABC",
                invoice_sequence=1,
                currency="USD",
                language="es",
                timezone="America/Guayaquil",
                is_active=True,
                is_verified=True,
                subscription_plan="basic"
            ),
            Company(
                name="Servicios XYZ",
                slug="servicios-xyz",
                ruc="4567891230001",
                address="Plaza Central 789, Cuenca",
                phone="+593 7 456 7890",
                email="ventas@serviciosxyz.com",
                website="https://serviciosxyz.com",
                iva_rate=12,
                ice_rate=0,
                irbpnr_rate=0,
                invoice_prefix="XYZ",
                invoice_sequence=1,
                currency="USD",
                language="es",
                timezone="America/Guayaquil",
                is_active=True,
                is_verified=False,
                subscription_plan="enterprise"
            )
        ]
        
        for company in companies:
            session.add(company)
        
        await session.commit()
        
        # Obtener las empresas creadas
        for company in companies:
            await session.refresh(company)
        
        # Crear usuarios para cada empresa
        users = []
        for i, company in enumerate(companies):
            # Usuario admin para cada empresa
            admin_user = User(
                company_id=company.id,
                email=f"admin@{company.slug}.com",
                username=f"admin_{company.slug}",
                full_name=f"Administrador {company.name}",
                hashed_password=get_password_hash("admin123"),
                role=UserRole.ADMIN,
                is_active=True,
                is_verified=True
            )
            users.append(admin_user)
            
            # Usuario vendedor para cada empresa
            vendedor_user = User(
                company_id=company.id,
                email=f"vendedor@{company.slug}.com",
                username=f"vendedor_{company.slug}",
                full_name=f"Vendedor {company.name}",
                hashed_password=get_password_hash("vendedor123"),
                role=UserRole.VENDEDOR,
                is_active=True,
                is_verified=True
            )
            users.append(vendedor_user)
            
            # Usuario contador para cada empresa
            contador_user = User(
                company_id=company.id,
                email=f"contador@{company.slug}.com",
                username=f"contador_{company.slug}",
                full_name=f"Contador {company.name}",
                hashed_password=get_password_hash("contador123"),
                role=UserRole.CONTADOR,
                is_active=True,
                is_verified=True
            )
            users.append(contador_user)
        
        for user in users:
            session.add(user)
        
        await session.commit()
        
        # Crear clientes para cada empresa
        clients = []
        for company in companies:
            # Clientes para TechCorp
            if company.slug == "techcorp":
                clients.extend([
                    Client(
                        company_id=company.id,
                        identification="1234567890",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="Juan Pérez",
                        address="Av. 9 de Octubre 123, Guayaquil",
                        phone="+593 99 123 4567",
                        email="juan.perez@email.com",
                        is_taxpayer=True,
                        retention_percentage=0
                    ),
                    Client(
                        company_id=company.id,
                        identification="1234567890001",
                        client_type=ClientType.PERSONA_JURIDICA,
                        full_name="Empresa ABC S.A.",
                        business_name="Empresa ABC S.A.",
                        address="Calle Comercial 456, Guayaquil",
                        phone="+593 4 234 5678",
                        email="contacto@empresaabc.com",
                        is_taxpayer=True,
                        retention_percentage=0
                    )
                ])
            
            # Clientes para Consultoría ABC
            elif company.slug == "consultoria-abc":
                clients.extend([
                    Client(
                        company_id=company.id,
                        identification="9876543210",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="María González",
                        address="Av. Amazonas 789, Quito",
                        phone="+593 98 987 6543",
                        email="maria.gonzalez@email.com",
                        is_taxpayer=True,
                        retention_percentage=0
                    )
                ])
            
            # Clientes para Servicios XYZ
            elif company.slug == "servicios-xyz":
                clients.extend([
                    Client(
                        company_id=company.id,
                        identification="4567891230",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="Carlos López",
                        address="Calle Larga 321, Cuenca",
                        phone="+593 97 456 7890",
                        email="carlos.lopez@email.com",
                        is_taxpayer=True,
                        retention_percentage=0
                    )
                ])
        
        for client in clients:
            session.add(client)
        
        await session.commit()
        
        # Crear categorías de productos para cada empresa
        categories = []
        for company in companies:
            categories.extend([
                ProductCategory(
                    company_id=company.id,
                    name="Software",
                    description="Productos de software y licencias",
                    is_active=True
                ),
                ProductCategory(
                    company_id=company.id,
                    name="Hardware",
                    description="Equipos y dispositivos",
                    is_active=True
                ),
                ProductCategory(
                    company_id=company.id,
                    name="Accesorios",
                    description="Accesorios y periféricos",
                    is_active=True
                )
            ])
        
        for category in categories:
            session.add(category)
        
        await session.commit()
        
        # Obtener las categorías creadas
        for category in categories:
            await session.refresh(category)
        
        # Crear productos para cada empresa
        products = []
        for i, company in enumerate(companies):
            # Obtener categorías de esta empresa
            company_categories = [cat for cat in categories if cat.company_id == company.id]
            
            if company_categories:
                software_cat = next(cat for cat in company_categories if cat.name == "Software")
                hardware_cat = next(cat for cat in company_categories if cat.name == "Hardware")
                accesorios_cat = next(cat for cat in company_categories if cat.name == "Accesorios")
                
                products.extend([
                    Product(
                        company_id=company.id,
                        code=f"SW001_{company.slug}",
                        name="Licencia Office 365",
                        description="Licencia anual de Microsoft Office 365",
                        category_id=software_cat.id,
                        unit_price=99.99,
                        cost_price=70.00,
                        currency="USD",
                        apply_iva=True,
                        apply_ice=False,
                        apply_irbpnr=False,
                        tax_type=TaxType.ZERO,  # Software con 0% de IVA
                        stock_quantity=50,
                        min_stock=10,
                        unit_measure="LIC",
                        is_active=True,
                        is_service=False
                    ),
                    Product(
                        company_id=company.id,
                        code=f"HW001_{company.slug}",
                        name="Laptop Dell Inspiron",
                        description="Laptop Dell Inspiron 15 pulgadas",
                        category_id=hardware_cat.id,
                        unit_price=899.99,
                        cost_price=650.00,
                        currency="USD",
                        apply_iva=True,
                        apply_ice=False,
                        apply_irbpnr=False,
                        tax_type=TaxType.EXEMPT,  # Hardware exento de IVA
                        stock_quantity=10,
                        min_stock=3,
                        unit_measure="UN",
                        is_active=True,
                        is_service=False
                    ),
                    Product(
                        company_id=company.id,
                        code=f"ACC001_{company.slug}",
                        name="Mouse Inalámbrico",
                        description="Mouse inalámbrico Logitech",
                        category_id=accesorios_cat.id,
                        unit_price=25.99,
                        cost_price=15.00,
                        currency="USD",
                        apply_iva=True,
                        apply_ice=False,
                        apply_irbpnr=False,
                        tax_type=TaxType.FIVE,  # Accesorios con 5% de IVA
                        stock_quantity=100,
                        min_stock=20,
                        unit_measure="UN",
                        is_active=True,
                        is_service=False
                    )
                ])
        
        for product in products:
            session.add(product)
        
        await session.commit()
        
        # Crear servicios para cada empresa
        services = []
        for company in companies:
            services.extend([
                Service(
                    company_id=company.id,
                    code=f"CONS001_{company.slug}",
                    name="Consultoría IT",
                    description="Servicios de consultoría en tecnologías de información",
                    category=ServiceCategory.CONSULTORIA,
                    unit_price=150.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.NO_OBJECT,  # Consultoría no objeto de IVA
                    is_active=True,
                    requires_approval=False
                ),
                Service(
                    company_id=company.id,
                    code=f"DES001_{company.slug}",
                    name="Desarrollo Web",
                    description="Desarrollo de aplicaciones web personalizadas",
                    category=ServiceCategory.DESARROLLO,
                    unit_price=200.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.ZERO,  # Desarrollo web con 0% de IVA
                    is_active=True,
                    requires_approval=True
                ),
                Service(
                    company_id=company.id,
                    code=f"MANT001_{company.slug}",
                    name="Mantenimiento de Sistemas",
                    description="Servicios de mantenimiento y soporte técnico",
                    category=ServiceCategory.MANTENIMIENTO,
                    unit_price=80.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.EXEMPT,  # Mantenimiento exento de IVA
                    is_active=True,
                    requires_approval=False
                )
            ])
        
        for service in services:
            session.add(service)
        
        await session.commit()
        
        print("✅ Datos de muestra creados exitosamente!")
        print(f"📊 Empresas creadas: {len(companies)}")
        print(f"👥 Usuarios creados: {len(users)}")
        print(f"👤 Clientes creados: {len(clients)}")
        print(f"📦 Categorías creadas: {len(categories)}")
        print(f"🛍️ Productos creados: {len(products)}")
        print(f"🔧 Servicios creados: {len(services)}")
        
        print("\n🔑 Credenciales de acceso:")
        for company in companies:
            print(f"\n🏢 {company.name} ({company.slug}):")
            print(f"   Admin: admin@{company.slug}.com / admin123")
            print(f"   Vendedor: vendedor@{company.slug}.com / vendedor123")
            print(f"   Contador: contador@{company.slug}.com / contador123")


if __name__ == "__main__":
    asyncio.run(create_sample_data())
