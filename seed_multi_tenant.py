#!/usr/bin/env python3
"""
Script para crear datos iniciales de prueba con soporte multi-tenant
"""

import asyncio
import uuid
from app.core.database import AsyncSessionLocal
from app.models import (
    Company,
    User,
    UserRole,
    Client,
    ClientType,
    ProductCategory,
    Product,
    Service,
    ServiceCategory,
    TaxType,
    Establishment,
    Warehouse,
    ProductStock,
    ProductStockMovement,
    StockMovementType,
    Bank,
    BankInterbank,
    PaymentFormSRI,
    PaymentForm,
    CreditType,
    CreditTypeEstado,
    Category,
    CategoryEstado,
    Seller,
    PriceType,
    ProductPrice,
    ServicePrice,
)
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
        
        # Crear establecimientos por empresa (puntos de emisión)
        establishments = []
        for company in companies:
            est = Establishment(
                company_id=company.id,
                point_emission="001",
                code="001",
                address=company.address,
                info=f"Default point of emission for {company.name}"
            )
            session.add(est)
            establishments.append(est)
        await session.commit()
        for est in establishments:
            await session.refresh(est)

        # Mapa de company_id a first establishment_id (point_emission_id default)
        company_to_establishment_id = {est.company_id: est.id for est in establishments}
        
        # Crear usuarios para cada empresa
        users = []
        for i, company in enumerate(companies):
            pe_id = company_to_establishment_id.get(company.id)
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
                pe_id = company_to_establishment_id.get(company.id)
                clients.extend([
                    Client(
                        company_id=company.id,
                        point_emission_id=pe_id,
                        identification="1234567890",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="Juan Pérez",
                        business_name=None,
                        province="Guayas",
                        canton="Guayaquil",
                        parish="Tarqui",
                        addresses=["Av. 9 de Octubre 123, Guayaquil"],
                        phones=["+593 99 123 4567"],
                        emails=["juan.perez@email.com"],
                        primary_address_index=0,
                        primary_phone_index=0,
                        primary_email_index=0,
                        is_taxpayer=True,
                        retention_percentage=0
                    ),
                    Client(
                        company_id=company.id,
                        point_emission_id=pe_id,
                        identification="1234567890001",
                        client_type=ClientType.PERSONA_JURIDICA,
                        full_name="Empresa ABC S.A.",
                        business_name="Empresa ABC S.A.",
                        province="Guayas",
                        canton="Guayaquil",
                        parish="Ximena",
                        addresses=["Calle Comercial 456, Guayaquil"],
                        phones=["+593 4 234 5678"],
                        emails=["contacto@empresaabc.com"],
                        primary_address_index=0,
                        primary_phone_index=0,
                        primary_email_index=0,
                        is_taxpayer=True,
                        retention_percentage=0
                    )
                ])
            
            # Clientes para Consultoría ABC
            elif company.slug == "consultoria-abc":
                pe_id = company_to_establishment_id.get(company.id)
                clients.extend([
                    Client(
                        company_id=company.id,
                        point_emission_id=pe_id,
                        identification="9876543210",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="María González",
                        business_name=None,
                        province="Pichincha",
                        canton="Quito",
                        parish="Iñaquito",
                        addresses=["Av. Amazonas 789, Quito"],
                        phones=["+593 98 987 6543"],
                        emails=["maria.gonzalez@email.com"],
                        primary_address_index=0,
                        primary_phone_index=0,
                        primary_email_index=0,
                        is_taxpayer=True,
                        retention_percentage=0
                    )
                ])
            
            # Clientes para Servicios XYZ
            elif company.slug == "servicios-xyz":
                pe_id = company_to_establishment_id.get(company.id)
                clients.extend([
                    Client(
                        company_id=company.id,
                        point_emission_id=pe_id,
                        identification="4567891230",
                        client_type=ClientType.PERSONA_NATURAL,
                        full_name="Carlos López",
                        business_name=None,
                        province="Azuay",
                        canton="Cuenca",
                        parish="El Sagrario",
                        addresses=["Calle Larga 321, Cuenca"],
                        phones=["+593 97 456 7890"],
                        emails=["carlos.lopez@email.com"],
                        primary_address_index=0,
                        primary_phone_index=0,
                        primary_email_index=0,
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
            pe_id = company_to_establishment_id.get(company.id)
            categories.extend([
                ProductCategory(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="Software",
                    description="Productos de software y licencias",
                    is_active=True
                ),
                ProductCategory(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="Hardware",
                    description="Equipos y dispositivos",
                    is_active=True
                ),
                ProductCategory(
                    company_id=company.id,
                    point_emission_id=pe_id,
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
            pe_id = company_to_establishment_id.get(company.id)
            
            if company_categories:
                software_cat = next(cat for cat in company_categories if cat.name == "Software")
                hardware_cat = next(cat for cat in company_categories if cat.name == "Hardware")
                accesorios_cat = next(cat for cat in company_categories if cat.name == "Accesorios")
                
                products.extend([
                    Product(
                        company_id=company.id,
                        point_emission_id=pe_id,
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
                        is_active=True
                    ),
                    Product(
                        company_id=company.id,
                        point_emission_id=pe_id,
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
                        is_active=True
                    ),
                    Product(
                        company_id=company.id,
                        point_emission_id=pe_id,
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
                        is_active=True
                    )
                ])
        
        for product in products:
            session.add(product)
        
        await session.commit()

        # Crear bodegas por empresa (multi-almacén)
        company_warehouses = {}
        all_warehouses = []
        for company in companies:
            pe_id = company_to_establishment_id.get(company.id)
            central = Warehouse(
                company_id=company.id,
                point_emission_id=pe_id,
                name="Bodega Central",
                location="Principal",
                is_active=True,
            )
            norte = Warehouse(
                company_id=company.id,
                point_emission_id=pe_id,
                name="Sucursal Norte",
                location="Norte",
                is_active=True,
            )
            session.add(central)
            session.add(norte)
            await session.flush()
            company_warehouses[company.id] = [central, norte]
            all_warehouses.extend([central, norte])
        await session.commit()

        # Inicializar stock por bodega para cada producto: poner todo en Bodega Central como INPUT
        for product in products:
            # Buscar bodegas de la empresa del producto
            whs = company_warehouses.get(product.company_id, [])
            if not whs:
                continue
            central = next((w for w in whs if w.name == "Bodega Central"), whs[0])

            # Crear registro de stock físico en la bodega central igual al stock_quantity del producto
            initial_qty = product.stock_quantity or 0

            # Crear o asegurar ProductStock (quantity = initial)
            stock = ProductStock(product_id=product.id, warehouse_id=central.id, quantity=initial_qty)
            session.add(stock)
            await session.flush()

            # Registrar movimiento de entrada (kardex) por esa cantidad
            if initial_qty and initial_qty > 0:
                pe_id = company_to_establishment_id.get(product.company_id)
                movement = ProductStockMovement(
                    company_id=product.company_id,
                    point_emission_id=pe_id,
                    product_id=product.id,
                    warehouse_id=central.id,
                    type=StockMovementType.INPUT,
                    quantity=initial_qty,
                    balance_after=initial_qty,
                    note="Entrada inicial por seed",
                )
                session.add(movement)
        
        await session.commit()
        
        # Crear servicios para cada empresa
        services = []
        for company in companies:
            # Crear códigos cortos para evitar exceder el límite de 20 caracteres
            slug_short = company.slug[:8] if len(company.slug) > 8 else company.slug  # Limitar slug a 8 caracteres
            pe_id = company_to_establishment_id.get(company.id)
            services.extend([
                Service(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    code=f"CONS001_{slug_short}",
                    name="Consultoría IT",
                    description="Servicios de consultoría en tecnologías de información",
                    category=ServiceCategory.CONSULTORIA,
                    unit_price=150.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.NO_OBJECT,  # Consultoría no objeto de IVA
                    is_active=True
                ),
                Service(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    code=f"DES001_{slug_short}",
                    name="Desarrollo Web",
                    description="Desarrollo de aplicaciones web personalizadas",
                    category=ServiceCategory.DESARROLLO,
                    unit_price=200.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.ZERO,  # Desarrollo web con 0% de IVA
                    is_active=True
                ),
                Service(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    code=f"MANT001_{slug_short}",
                    name="Mantenimiento de Sistemas",
                    description="Servicios de mantenimiento y soporte técnico",
                    category=ServiceCategory.MANTENIMIENTO,
                    unit_price=80.00,
                    currency="USD",
                    apply_iva=True,
                    apply_ice=False,
                    apply_irbpnr=False,
                    tax_type=TaxType.EXEMPT,  # Mantenimiento exento de IVA
                    is_active=True
                )
            ])
        
        for service in services:
            session.add(service)
        
        await session.commit()
        
        # Crear bancos solo para la empresa techcorp
        techcorp_company = next((c for c in companies if c.slug == "techcorp"), None)
        banks = []
        if techcorp_company:
            pe_id = company_to_establishment_id.get(techcorp_company.id)
            banks = [
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Machala - Interbancario",
                    type_gestion="Interbancario",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Pacífico",
                    type_gestion="Propio",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Pacífico - Interbancario",
                    type_gestion="Interbancario",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Internacional",
                    type_gestion="Propio",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Pichincha",
                    type_gestion="Propio",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash BanEcuador",
                    type_gestion="Propio",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Pacífico - Autorizaciones",
                    type_gestion="Interbancario",
                    operation="Autorización",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Guayaquil - Interbancario",
                    type_gestion="Interbancario",
                    operation="Cobro",
                    is_active=True
                ),
                Bank(
                    id=str(uuid.uuid4()),
                    company_id=techcorp_company.id,
                    point_emission_id=pe_id,
                    name="Cash Guayaquil",
                    type_gestion="Propio",
                    operation="Cobro",
                    is_active=True
                )
            ]
            
            # Guardar los IDs de los bancos interbancarios
            cash_guayaquil_interbank_id = None
            cash_pacifico_interbank_id = None
            for bank in banks:
                session.add(bank)
                if bank.name == "Cash Guayaquil - Interbancario":
                    cash_guayaquil_interbank_id = bank.id
                elif bank.name == "Cash Pacífico - Interbancario":
                    cash_pacifico_interbank_id = bank.id
            
            await session.commit()
            
            # Crear registros de interbanks para Cash Guayaquil - Interbancario
            if cash_guayaquil_interbank_id:
                interbanks_data = [
                    ("Banco Bolivariano", "0037"),
                    ("Banco Coopnacional", "0064"),
                    ("Banco De Guayaquil", "0017"),
                    ("Banco Del Austro", "0035"),
                    ("Banco Del Pacífico", "0030"),
                    ("Banco General Rumiñahui", "0042"),
                    ("Banco Pichincha", "0010"),
                    ("Banco Procredit", "0060"),
                    ("Banco Produbanco", "0036"),
                    ("Banco Solidario", "0059"),
                    ("Bancodesarrollo", "0068"),
                    ("Coop. A. Y C. Alianza Financiera De Cotopaxi Ltda", "0854"),
                    ("Coop. A. Y C. Ambato Ltda", "0414"),
                    ("Coop. A. Y C. Artesanos Ltda", "0417"),
                    ("Coop. A. Y C. Atuntaqui Limitada", "0086"),
                    ("Coop. A. Y C. Calceta Ltda", "0087"),
                    ("Coop. A. Y C. Chone Ltda", "0067"),
                    ("Coop. A. Y C. Coca Ltda", "0607"),
                    ("Coop. A. Y C. Comercio Ltda", "0088"),
                    ("Coop. A. Y C. Coopac Austro Ltda", "0125"),
                    ("Coop. A. Y C. Crea Limitada", "0684"),
                    ("Coop. A. Y C. De La Pequeña Empresa Biblian Limitada", "0078"),
                    ("Coop. A. Y C. De La Pequeña Empresa Cacpe Zamora Chinchipe Ltda.", "0602"),
                    ("Coop. A. Y C. De La Pequeña Empresa De Pastaza Limitada", "0089"),
                    ("Coop. A. Y C. De La Pequeña Empresa Gualaquiza", "0402"),
                    ("Coop. A. Y C. Educadores De Chimborazo Ltda", "0292"),
                    ("Coop. A. Y C. Educadores De Pastaza Ltda", "0204"),
                    ("Coop. A. Y C. Educadores Y Asociados Zamora Chinchipe", "0698"),
                    ("Coop. A. Y C. El Sagrario Ltda", "0069"),
                    ("Coop. A. Y C. Erco Limitada", "0410"),
                    ("Coop. A. Y C. Huancavilca Ltda", "0408"),
                    ("Coop. A. Y C. Jardin Azuayo Limitada", "0015"),
                    ("Coop. A. Y C. Juventud Ecuatoriana Progresista Limitada", "0091"),
                    ("Coop. A. Y C. Kullki Wasi Ltda", "0972"),
                    ("Coop. A. Y C. Los Andes Latinos Ltda", "0679"),
                    ("Coop. A. Y C. Magisterio Manabita Limitada", "0848"),
                    ("Coop. A. Y C. Mushuc Runa Ltda", "0412"),
                    ("Coop. A. Y C. Mushuk Kawsay Ltda", "0275"),
                    ("Coop. A. Y C. Oscus Limitada", "0076"),
                    ("Coop. A. Y C. Pablo Muñoz Vega Limitada", "0093"),
                    ("Coop. A. Y C. Padre Julian Lorente Ltda", "0077"),
                    ("Coop. A. Y C. Pilahuin Tio Limitada", "0608"),
                    ("Coop. A. Y C. Policia Nacional Limitada", "0053"),
                    ("Coop. A. Y C. Riobamba Ltda", "0080"),
                    ("Coop. A. Y C. San Francisco Ltda", "0081"),
                    ("Coop. A. Y C. San Jose Limitada", "0082"),
                    ("Coop. A. Y C. Santa Maria De La Manga Del Cura Ltda", "0893"),
                    ("Coop. A. Y C. Tena Ltda", "0276"),
                    ("Coop. A. Y C. Tulcan Limitada", "0220"),
                    ("Coop. A. Y C. Vicentina Manuel Esteban Godoy Ortega Limitada", "0092"),
                    ("Coop. A. Y C. 13 De Abril", "0692"),
                    ("Coop. A. Y C. 15 De Abril Ltda", "0057"),
                    ("Coop. A. Y C. 29 De Octubre Ltda", "0095"),
                    ("Coop. A. Y C. 4 De Octubre", "0294"),
                    ("Coop. A. Y C. 9 De Octubre Ltda", "0325"),
                ]
                
                interbanks = [
                    BankInterbank(
                        id=str(uuid.uuid4()),
                        bank_id=cash_guayaquil_interbank_id,
                        company_id=techcorp_company.id,
                        point_emission_id=pe_id,
                        name=name,
                        bce_code=bce_code,
                        is_active=True
                    )
                    for name, bce_code in interbanks_data
                ]
                
                for interbank in interbanks:
                    session.add(interbank)
                
                await session.commit()
            
            # Crear registros de interbanks para Cash Pacífico - Interbancario
            if cash_pacifico_interbank_id:
                interbanks_pacifico_data = [
                    ("Asociacion Mutualista A Y C Para La Vivienda Imbabura", "83"),
                    ("Banco Amazonas", "34"),
                    ("Banco Amibank", "3C"),
                    ("Banco Bolivariano", "37"),
                    ("Banco Capital", "19"),
                    ("Banco Comercial De Manabí", "39"),
                    ("Banco Coopnacional", "73"),
                    ("Banco De Guayaquil", "17"),
                    ("Banco De Loja", "29"),
                    ("Banco De Machala", "25"),
                    ("Banco Del Austro", "35"),
                    ("Banco Del Bank", "31"),
                    ("Banco General Rumiñahui", "42"),
                    ("Banco Litoral", "43"),
                    ("Banco Pichincha", "10"),
                    ("Banco Procredit", "95"),
                    ("Banco Produbanco", "36"),
                    ("Banco Solidario", "59"),
                    ("Bancodesarrollo", "71"),
                    ("Caja Central Financoop", "48"),
                    ("Coop. A. Y C. Accion Tungurahua Ltda", "2H"),
                    ("Coop. A. Y C. Alfonso Jaramillo Leon Caja", "1V"),
                    ("Coop. A. Y C. Alianza Del Valle Limitada", "46"),
                    ("Coop. A. Y C. Alianza Financiera De Cotopaxi Ltda", "85"),
                    ("Coop. A. Y C. Alianza Minas Ltda", "1P"),
                    ("Coop. A. Y C. Ambato Ltda", "2G"),
                    ("Coop. A. Y C. Andina Ltda", "2O"),
                    ("Coop. A. Y C. Artesanos Ltda", "2J"),
                    ("Coop. A. Y C. Atuntaqui Limitada", "84"),
                    ("Coop. A. Y C. Calceta Ltda", "118"),
                    ("Coop. A. Y C. Camara De Comercio De Ambato Ltda", "1G"),
                    ("Coop. A. Y C. Camara De Comercio Indigena De Guamote Ltda", "2X"),
                    ("Coop. A. Y C. Casag", "3S"),
                    ("Coop. A. Y C. Chibuleo Limitada", "6T"),
                    ("Coop. A. Y C. Chone Ltda", "1B"),
                    ("Coop. A. Y C. Coca Ltda", "3N"),
                    ("Coop. A. Y C. Comercio Ltda", "86"),
                    ("Coop. A. Y C. Coopac Austro Ltda", "6M"),
                    ("Coop. A. Y C. Cooprogreso Limitada", "67"),
                    ("Coop. A. Y C. Crea Limitada", "6N"),
                    ("Coop. A. Y C. Cristo Rey", "2Q"),
                    ("Coop. A. Y C. De La Pequeña Empresa Biblian Limitada", "54"),
                    ("Coop. A. Y C. De La Pequeña Empresa Cacpe Yantzaza Ltda", "3F"),
                    ("Coop. A. Y C. De La Pequeña Empresa Cacpe Zamora Chinchipe Ltda.", "3H"),
                    ("Coop. A. Y C. De La Pequeña Empresa De Cotopaxi Limitada", "5S"),
                    ("Coop. A. Y C. De La Pequeña Empresa De Pastaza Limitada", "66"),
                    ("Coop. A. Y C. De La Pequeña Empresa Gualaquiza", "1O"),
                    ("Coop. A. Y C. De Los Servidores Publicos Del Ministerio De Educacion Y Cultura", "3L"),
                    ("Coop. A. Y C. Del Emigrante Ecuatoriano Y Su Familia Ltda", "7Y"),
                    ("Coop. A. Y C. Educadores De Pastaza Ltda", "3J"),
                    ("Coop. A. Y C. Educadores De Tungurahua Ltda", "2F"),
                    ("Coop. A. Y C. Educadores Tulcan Ltda", "7W"),
                    ("Coop. A. Y C. Educadores Y Asociados Zamora Chinchipe", "7I"),
                    ("Coop. A. Y C. El Sagrario Ltda", "80"),
                    ("Coop. A. Y C. Erco Limitada", "2D"),
                    ("Coop. A. Y C. Fernando Daquilema Limitada", "5X"),
                    ("Coop. A. Y C. Guamote Ltda", "6A"),
                    ("Coop. A. Y C. Guaranda Ltda", "82"),
                    ("Coop. A. Y C. Huancavilca Ltda", "1U"),
                    ("Coop. A. Y C. Indigena Alfa Y Omega Ltda", "6E"),
                    ("Coop. A. Y C. Integracion Desarrollo Y Futuro Limitada", "2C"),
                    ("Coop. A. Y C. Jardin Azuayo Limitada", "94"),
                    ("Coop. A. Y C. Juventud Ecuatoriana Progresista Limitada", "33"),
                    ("Coop. A. Y C. La Benefica Ltda", "8D"),
                    ("Coop. A. Y C. La Dolorosa Ltda", "75"),
                    ("Coop. A. Y C. La Merced Limitada", "1W"),
                    ("Coop. A. Y C. La Union Ltda", "7R"),
                    ("Coop. A. Y C. Los Andes Latinos Ltda", "6G"),
                    ("Coop. A. Y C. Lucha Campesina", "5Z"),
                    ("Coop. A. Y C. Mujeres Unidas Tantanakushka Warmikunapac", "2L"),
                    ("Coop. A. Y C. Mushuc Runa Ltda", "2E"),
                    ("Coop. A. Y C. Mushuk Kawsay Ltda", "1N"),
                    ("Coop. A. Y C. Once De Junio Ltda", "96"),
                    ("Coop. A. Y C. Oscus Limitada", "78"),
                    ("Coop. A. Y C. Pablo Muñoz Vega Limitada", "88"),
                    ("Coop. A. Y C. Padre Julian Lorente Ltda", "58"),
                    ("Coop. A. Y C. Policia Nacional Limitada", "1T"),
                    ("Coop. A. Y C. Prevision Ahorro Y Desarollo Ltda", "64"),
                    ("Coop. A. Y C. Provida Ltda", "1X"),
                    ("Coop. A. Y C. Puellaro Ltda", "1J"),
                    ("Coop. A. Y C. Puerto Orellana Ltda", "IJ"),
                    ("Coop. A. Y C. Riochico", "7Q"),
                    ("Coop. A. Y C. San Antonio Limitada", "2M"),
                    ("Coop. A. Y C. San Francisco De Asis Ltda", "49"),
                    ("Coop. A. Y C. San Francisco Ltda", "81"),
                    ("Coop. A. Y C. San Gabriel Ltda", "2Y"),
                    ("Coop. A. Y C. San Jose Limitada", "55"),
                    ("Coop. A. Y C. San Jose Sj", "1Z"),
                    ("Coop. A. Y C. San Martin De Tisaleo Ltda", "7S"),
                    ("Coop. A. Y C. San Miguel De Los Bancos Ltda", "1S"),
                    ("Coop. A. Y C. Señor De Giron", "2B"),
                    ("Coop. A. Y C. Sol De Los Andes Ltda Chimborazo", "7V"),
                    ("Coop. A. Y C. Sumac Llacta Ltda", "5Y"),
                    ("Coop. A. Y C. Tena Ltda", "3E"),
                    ("Coop. A. Y C. Tulcan Limitada", "89"),
                    ("Coop. A. Y C. Vicentina Manuel Esteban Godoy Ortega Limitada", "57"),
                    ("Coop. A. Y C. 15 De Abril Ltda", "1E"),
                    ("Coop. A. Y C. 20 De Febrero Ltda", "6D"),
                    ("Coop. A. Y C. 23 De Julio Limitada", "72"),
                    ("Coop. A. Y C. 29 De Octubre Ltda", "68"),
                    ("Coop. A. Y C. 4 De Octubre", "2W"),
                    ("Coop. A. Y C. 9 De Octubre Ltda", "56"),
                ]
                
                interbanks_pacifico = [
                    BankInterbank(
                        id=str(uuid.uuid4()),
                        bank_id=cash_pacifico_interbank_id,
                        company_id=techcorp_company.id,
                        point_emission_id=pe_id,
                        name=name,
                        bce_code=bce_code,
                        is_active=True
                    )
                    for name, bce_code in interbanks_pacifico_data
                ]
                
                for interbank in interbanks_pacifico:
                    session.add(interbank)
                
                await session.commit()
        
        # Crear formas de pago SRI
        payment_forms_sri = [
            PaymentFormSRI(
                code="01",
                name="Sin utilización del sistema financiero",
                is_active=True
            ),
            PaymentFormSRI(
                code="15",
                name="Compensación de Deudas",
                is_active=True
            ),
            PaymentFormSRI(
                code="16",
                name="Tarjeta de Débito",
                is_active=True
            ),
            PaymentFormSRI(
                code="17",
                name="Dinero Electrónico",
                is_active=False
            ),
            PaymentFormSRI(
                code="18",
                name="Tarjeta de Prepago",
                is_active=False
            ),
            PaymentFormSRI(
                code="19",
                name="Tarjeta de Crédito",
                is_active=True
            ),
            PaymentFormSRI(
                code="20",
                name="Otros con utilización del sistema financiero",
                is_active=True
            ),
            PaymentFormSRI(
                code="21",
                name="Endoso de Títulos",
                is_active=False
            )
        ]
        
        for payment_form_sri in payment_forms_sri:
            session.add(payment_form_sri)
        
        await session.commit()
        
        # Refrescar los PaymentFormSRI para obtener sus IDs
        for payment_form_sri in payment_forms_sri:
            await session.refresh(payment_form_sri)
        
        # Crear diccionario para mapear códigos de PaymentFormSRI a IDs
        sri_code_to_id = {pfs.code: pfs.id for pfs in payment_forms_sri}
        
        # Obtener la primera empresa (techcorp) para asociar las formas de pago
        techcorp_company = next((c for c in companies if c.slug == "techcorp"), companies[0])
        pe_id = company_to_establishment_id.get(techcorp_company.id)
        
        # Crear formas de pago
        payment_forms = [
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="EFE001",
                name="Efectivo",
                payment_form_sri_id=sri_code_to_id.get("01"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="FAL001",
                name="Fallecimiento",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="CHE001",
                name="Cheque",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="TRA001",
                name="Transferencia",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="TDE001",
                name="Tarjeta de Débito",
                payment_form_sri_id=sri_code_to_id.get("16"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="TCR001",
                name="Tarjeta de crédito",
                payment_form_sri_id=sri_code_to_id.get("19"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="NCR001",
                name="Nota de Crédito",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DEP001",
                name="Depósito",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="WIL001",
                name="Wildantec",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="WAR001",
                name="Wilson Araujo",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="JQU001",
                name="Juan Quilumba",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="JRU001",
                name="John Rumipamba",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="RBE001",
                name="Rafael Bernal",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="MAL001",
                name="Maria Alban",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="BGU001",
                name="Byron Guerrero",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="RPA001",
                name="Roberto Paucay",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="AAL001",
                name="Alex Alban",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="VLO001",
                name="Vinicio Lopez",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="MAR001",
                name="Miguel Arcos",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="MAB001",
                name="Martin Abril",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="AVR001",
                name="Anticipo Varios",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="APR001",
                name="Anticipo Proveedores",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=False,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="TCP001",
                name="Tarjeta De Credito Por Pagar",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=False,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DEC001",
                name="Descuento En Compras",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=False,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="GND001",
                name="Gastos No Deducible",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=False,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DCL001",
                name="Devolucion Clientes",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="RDI001",
                name="Rrefinanciamineto Ditec",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="AOR001",
                name="Alexis Ortiz",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="KTA001",
                name="Karina Tandalla",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="TPE001",
                name="Tatiana Perez",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="SMO001",
                name="Stefania Morales",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="MVE001",
                name="Mery Vera",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DTP001",
                name="Decimo Tercero  Por Pagar",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DPA001",
                name="Depositos Por Averiguar",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="REF001",
                name="Refinanciamiento",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="MED001",
                name="Mediacion",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="RPI001",
                name="Refinanciamiento Por Imcumplimiento",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="IVR001",
                name="Ingresos Varios",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=False,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="ACO001",
                name="Ajuste Cobro",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DME001",
                name="Devolucion Mercaderia",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DEV001",
                name="Descuento en Ventas",
                payment_form_sri_id=sri_code_to_id.get("01"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="CIN001",
                name="Cuentas Incobrables",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="CPC001",
                name="Comision Por Cobro",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=False,
                apply_sell=True,
                is_active=True
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="CCO001",
                name="Cuenta Contable",
                payment_form_sri_id=sri_code_to_id.get("01"),
                apply_get=True,
                apply_sell=True,
                is_active=False
            ),
            PaymentForm(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                code="DBA001",
                name="Débito Bancario",
                payment_form_sri_id=sri_code_to_id.get("20"),
                apply_get=True,
                apply_sell=True,
                is_active=True
            )
        ]
        
        for payment_form in payment_forms:
            session.add(payment_form)
        
        await session.commit()
        
        # Crear tipos de crédito para techcorp
        credit_types = [
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="Contado",
                cuotas=1,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=10
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="8 Días",
                cuotas=1,
                aplica_compra=False,
                aplica_venta=False,
                estado=CreditTypeEstado.activo,
                orden=15
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="15 Días",
                cuotas=1,
                aplica_compra=True,
                aplica_venta=False,
                estado=CreditTypeEstado.activo,
                orden=20
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="30 Días",
                cuotas=1,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=25
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="45 Días",
                cuotas=1,
                aplica_compra=True,
                aplica_venta=False,
                estado=CreditTypeEstado.activo,
                orden=30
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="30-60 Días",
                cuotas=2,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=35
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="30-60-90 Días",
                cuotas=3,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=40
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="3M - semanal",
                cuotas=13,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=45
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="4 Meses",
                cuotas=4,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=50
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="5 Meses",
                cuotas=5,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=55
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="6 Meses",
                cuotas=6,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=60
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="6M - semanal",
                cuotas=25,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=65
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="7 Meses",
                cuotas=7,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=70
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="8 Meses",
                cuotas=8,
                aplica_compra=True,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=75
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="9 Meses",
                cuotas=9,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=80
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="10 Meses",
                cuotas=10,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=85
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="11Meses",
                cuotas=11,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=90
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="12 Meses",
                cuotas=12,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=95
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="13 Meses",
                cuotas=13,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=100
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="14 Meses",
                cuotas=14,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=105
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="15 Meses",
                cuotas=15,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=110
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="16 Meses",
                cuotas=16,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=115
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="17 Meses",
                cuotas=17,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=120
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="18 Meses",
                cuotas=18,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=125
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="19 Meses",
                cuotas=19,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=130
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="20 Meses",
                cuotas=20,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=135
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="21 Meses",
                cuotas=21,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=140
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="22 Meses",
                cuotas=22,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=145
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="23 Meses",
                cuotas=23,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=150
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="24 Meses",
                cuotas=24,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=155
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="25 Meses",
                cuotas=25,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=160
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="26 Meses",
                cuotas=26,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=165
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="27 meses",
                cuotas=27,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=170
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="28 Meses",
                cuotas=28,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=175
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="29 Meses",
                cuotas=29,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=180
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="30 Meses",
                cuotas=30,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=185
            ),
            CreditType(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="32 Meses",
                cuotas=32,
                aplica_compra=False,
                aplica_venta=True,
                estado=CreditTypeEstado.activo,
                orden=186
            )
        ]
        
        for credit_type in credit_types:
            session.add(credit_type)
        
        await session.commit()
        
        # Crear categorías para techcorp
        categories_list = [
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="CESANTE",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="CESANTE INCOBRABLE",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DESCUENTO - INCUMPLIMIENTO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="FUERZAS ARMADAS",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="FUERZAS ARMADAS-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="GAD",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="GAD-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="INCOBRABLES",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="JUBILADOS",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="JUBILADOS-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MEDIACION- BANCO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MEDIACION-BANCO-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MINISTERIO DE SALUD",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MINISTERIO DE SALUD-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MINISTERIOS",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MINISTERIOS-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="PRIVADOS",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="PRIVADOS-CANDADO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="REFIN - BANCO",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="ROL",
                cash=True,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="COLABORADORES",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="CONTADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DEPOSITO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DEPOSITO-CANDADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DEPOSITO-DESCUENTO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DEPOSITO-DESCUENTO-CANDADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DESCUENTO-BANCO-CANDADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="DESCUENTOS-BANCO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="EMPRESAS",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MEDIACION",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MEDIACION- REFINANCIAMIENTO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="MEDIACION-CANDADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="REF UNIFICADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="REFI- MEDIACION-CANDADO",
                cash=False,
                estado=CategoryEstado.activo
            ),
            Category(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                name="REFINANCIAMIENTO",
                cash=False,
                estado=CategoryEstado.activo
            )
        ]
        
        for category in categories_list:
            session.add(category)
        
        await session.commit()
        
        # Refrescar categorías y tipos de crédito para obtener sus IDs
        for category in categories_list:
            await session.refresh(category)
        for credit_type in credit_types:
            await session.refresh(credit_type)
        
        # Crear diccionarios para mapear nombres a IDs
        category_name_to_id = {cat.name: cat.id for cat in categories_list}
        credit_type_name_to_id = {ct.name: ct.id for ct in credit_types}
        
        # Crear 5 clientes con categorías y tipos de crédito para techcorp
        new_clients = [
            Client(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                identification="0987654321",
                client_type=ClientType.PERSONA_NATURAL,
                full_name="Roberto Martínez",
                business_name=None,
                province="Guayas",
                canton="Guayaquil",
                parish="Tarqui",
                addresses=["Av. 9 de Octubre 456, Guayaquil"],
                phones=["+593 99 234 5678"],
                emails=["roberto.martinez@email.com"],
                primary_address_index=0,
                primary_phone_index=0,
                primary_email_index=0,
                category_id=category_name_to_id.get("PRIVADOS"),
                credit_type_id=credit_type_name_to_id.get("Contado"),  # Efectivo
                is_taxpayer=True,
                retention_percentage=0
            ),
            Client(
                company_id=techcorp_company.id,
                identification="0987654322001",
                client_type=ClientType.PERSONA_JURIDICA,
                full_name="Empresa Comercial XYZ S.A.",
                business_name="Empresa Comercial XYZ S.A.",
                province="Guayas",
                canton="Guayaquil",
                parish="Ximena",
                addresses=["Calle Principal 789, Guayaquil"],
                phones=["+593 4 345 6789"],
                emails=["contacto@xyzcomercial.com"],
                primary_address_index=0,
                primary_phone_index=0,
                primary_email_index=0,
                category_id=category_name_to_id.get("EMPRESAS"),
                credit_type_id=credit_type_name_to_id.get("30 Días"),
                is_taxpayer=True,
                retention_percentage=0
            ),
            Client(
                company_id=techcorp_company.id,
                point_emission_id=pe_id,
                identification="0987654322",
                client_type=ClientType.PERSONA_NATURAL,
                full_name="Ana Rodríguez",
                business_name=None,
                province="Guayas",
                canton="Guayaquil",
                parish="Sauces",
                addresses=["Av. Francisco de Orellana 123, Guayaquil"],
                phones=["+593 99 345 6789"],
                emails=["ana.rodriguez@email.com"],
                primary_address_index=0,
                primary_phone_index=0,
                primary_email_index=0,
                category_id=category_name_to_id.get("JUBILADOS"),
                credit_type_id=credit_type_name_to_id.get("30-60 Días"),
                is_taxpayer=True,
                retention_percentage=0
            ),
            Client(
                company_id=techcorp_company.id,
                identification="0987654323",
                client_type=ClientType.PERSONA_NATURAL,
                full_name="Carlos Mendoza",
                business_name=None,
                province="Guayas",
                canton="Guayaquil",
                parish="Kennedy",
                addresses=["Av. Kennedy 567, Guayaquil"],
                phones=["+593 99 456 7890"],
                emails=["carlos.mendoza@email.com"],
                primary_address_index=0,
                primary_phone_index=0,
                primary_email_index=0,
                category_id=category_name_to_id.get("FUERZAS ARMADAS"),
                credit_type_id=credit_type_name_to_id.get("6 Meses"),
                is_taxpayer=True,
                retention_percentage=0
            ),
            Client(
                company_id=techcorp_company.id,
                identification="0987654323001",
                client_type=ClientType.PERSONA_JURIDICA,
                full_name="Servicios Públicos ABC C.A.",
                business_name="Servicios Públicos ABC C.A.",
                province="Guayas",
                canton="Guayaquil",
                parish="Centro",
                addresses=["Av. Olmedo 234, Guayaquil"],
                phones=["+593 4 456 7890"],
                emails=["info@serviciosabc.com"],
                primary_address_index=0,
                primary_phone_index=0,
                primary_email_index=0,
                category_id=category_name_to_id.get("GAD"),
                credit_type_id=credit_type_name_to_id.get("12 Meses"),
                is_taxpayer=True,
                retention_percentage=0
            )
        ]
        
        for client in new_clients:
            session.add(client)
        
        await session.commit()
        
        # Crear 1 vendedor para techcorp
        seller = Seller(
            company_id=techcorp_company.id,
            point_emission_id=pe_id,
            identification="0987654324",
            seller_type="persona_natural",
            full_name="Pedro Vendedor",
            business_name=None,
            province="Guayas",
            canton="Guayaquil",
            parish="Tarqui",
            addresses=["Av. 9 de Octubre 890, Guayaquil"],
            phones=["+593 99 567 8901"],
            emails=["pedro.vendedor@techcorp.com"],
            primary_address_index=0,
            primary_phone_index=0,
            primary_email_index=0,
            is_taxpayer=True,
            retention_percentage=0,
            is_active=True
        )
        
        session.add(seller)
        await session.commit()
        
        # Crear tipos de precios para cada empresa
        price_types = []
        for company in companies:
            pe_id = company_to_establishment_id.get(company.id)
            company_price_types = [
                PriceType(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="Contado",
                    description="Precio de contado",
                    is_active=True
                ),
                PriceType(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="Crédito",
                    description="Precio a crédito",
                    is_active=True
                ),
                PriceType(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="3 Meses",
                    description="Precio a 3 meses",
                    is_active=True
                ),
                PriceType(
                    company_id=company.id,
                    point_emission_id=pe_id,
                    name="6 Meses",
                    description="Precio a 6 meses",
                    is_active=True
                ),
            ]
            price_types.extend(company_price_types)
            for pt in company_price_types:
                session.add(pt)
        
        await session.commit()
        
        # Refrescar los tipos de precios para obtener sus IDs
        for pt in price_types:
            await session.refresh(pt)
        
        # Crear diccionario para mapear nombres de tipos de precios a IDs por empresa
        price_type_map = {}
        for pt in price_types:
            if pt.company_id not in price_type_map:
                price_type_map[pt.company_id] = {}
            price_type_map[pt.company_id][pt.name] = pt.id
        
        # Asociar precios a algunos productos de ejemplo
        product_prices = []
        for product in products:
            company_price_types = price_type_map.get(product.company_id, {})
            if company_price_types:
                # Precio contado (mismo que unit_price)
                if "Contado" in company_price_types:
                    product_prices.append(ProductPrice(
                        product_id=product.id,
                        price_type_id=company_price_types["Contado"],
                        price=product.unit_price,
                        currency=product.currency
                    ))
                # Precio crédito (10% más caro)
                if "Crédito" in company_price_types:
                    product_prices.append(ProductPrice(
                        product_id=product.id,
                        price_type_id=company_price_types["Crédito"],
                        price=product.unit_price * 1.10,
                        currency=product.currency
                    ))
                # Precio 3 meses (15% más caro)
                if "3 Meses" in company_price_types:
                    product_prices.append(ProductPrice(
                        product_id=product.id,
                        price_type_id=company_price_types["3 Meses"],
                        price=product.unit_price * 1.15,
                        currency=product.currency
                    ))
                # Precio 6 meses (20% más caro)
                if "6 Meses" in company_price_types:
                    product_prices.append(ProductPrice(
                        product_id=product.id,
                        price_type_id=company_price_types["6 Meses"],
                        price=product.unit_price * 1.20,
                        currency=product.currency
                    ))
        
        for pp in product_prices:
            session.add(pp)
        
        await session.commit()
        
        # Asociar precios a algunos servicios de ejemplo
        service_prices = []
        for service in services:
            company_price_types = price_type_map.get(service.company_id, {})
            if company_price_types:
                # Precio contado (mismo que unit_price)
                if "Contado" in company_price_types:
                    service_prices.append(ServicePrice(
                        service_id=service.id,
                        price_type_id=company_price_types["Contado"],
                        price=service.unit_price,
                        currency=service.currency
                    ))
                # Precio crédito (10% más caro)
                if "Crédito" in company_price_types:
                    service_prices.append(ServicePrice(
                        service_id=service.id,
                        price_type_id=company_price_types["Crédito"],
                        price=service.unit_price * 1.10,
                        currency=service.currency
                    ))
                # Precio 3 meses (15% más caro)
                if "3 Meses" in company_price_types:
                    service_prices.append(ServicePrice(
                        service_id=service.id,
                        price_type_id=company_price_types["3 Meses"],
                        price=service.unit_price * 1.15,
                        currency=service.currency
                    ))
                # Precio 6 meses (20% más caro)
                if "6 Meses" in company_price_types:
                    service_prices.append(ServicePrice(
                        service_id=service.id,
                        price_type_id=company_price_types["6 Meses"],
                        price=service.unit_price * 1.20,
                        currency=service.currency
                    ))
        
        for sp in service_prices:
            session.add(sp)
        
        await session.commit()
        
        print("✅ Datos de muestra creados exitosamente!")
        print(f"📊 Empresas creadas: {len(companies)}")
        print(f"👥 Usuarios creados: {len(users)}")
        print(f"👤 Clientes creados: {len(clients) + len(new_clients)} ({len(clients)} iniciales + {len(new_clients)} con categorías y créditos)")
        print(f"👨‍💼 Vendedores creados: 1 (solo para techcorp)")
        print(f"🏢 Establecimientos creados: {len(establishments)} (1 por empresa)")
        print(f"📦 Categorías creadas: {len(categories)}")
        print(f"🛍️ Productos creados: {len(products)}")
        print(f"🏬 Bodegas creadas: {len(all_warehouses)} (2 por empresa)")
        print(f"🔧 Servicios creados: {len(services)}")
        if banks:
            print(f"🏦 Bancos creados: {len(banks)} (solo para techcorp)")
        print(f"💳 Formas de pago SRI creadas: {len(payment_forms_sri)}")
        print(f"💰 Formas de pago creadas: {len(payment_forms)} (solo para techcorp)")
        print(f"💳 Tipos de crédito creados: {len(credit_types)} (solo para techcorp)")
        print(f"📁 Categorías creadas: {len(categories_list)} (solo para techcorp)")
        print(f"💰 Tipos de precios creados: {len(price_types)} ({len(price_types) // len(companies)} por empresa)")
        print(f"💵 Precios de productos creados: {len(product_prices)}")
        print(f"💵 Precios de servicios creados: {len(service_prices)}")
        
        print("\n🔑 Credenciales de acceso:")
        for company in companies:
            print(f"\n🏢 {company.name} ({company.slug}):")
            print(f"   Admin: admin@{company.slug}.com / admin123")
            print(f"   Vendedor: vendedor@{company.slug}.com / vendedor123")
            print(f"   Contador: contador@{company.slug}.com / contador123")


if __name__ == "__main__":
    asyncio.run(create_sample_data())
