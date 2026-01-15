#!/usr/bin/env python3
"""
Seeder para poblar la tabla retention_types con códigos de IVA para la empresa techcorp
"""

import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.company import Company
from app.models.retention import RetentionType


async def seed_retention_types():
    async with AsyncSessionLocal() as session:
        # 1. Buscar la empresa 'techcorp'
        stmt = select(Company).where(Company.slug == "techcorp")
        result = await session.execute(stmt)
        company = result.scalar_one_or_none()

        if not company:
            print("Error: La empresa 'techcorp' no existe. Ejecuta primero seed_multi_tenant.py")
            return

        print(f"Encontrada empresa: {company.name} (ID: {company.id})")

        # 2. Definir los datos a insertar
        # Nombre | Tipo | Porcentaje | SRI Code
        retention_types_data = [
            {"name": "Retención básico de IVA sobre bienes", "type": "IVA", "percentage": 30, "sri_code": "1"},
            {"name": "Retención IVA sobre servicios", "type": "IVA", "percentage": 70, "sri_code": "2"},
            {"name": "Retención del 100 del IVA", "type": "IVA", "percentage": 100, "sri_code": "3"},
            {"name": "Retención de IVA presuntivo por Editores a Margen de Comercialización Voceadores", "type": "IVA", "percentage": 100, "sri_code": "4"},
            {"name": "Retención IVA Venta Periódicos y/o Revistas a Distribuidores", "type": "IVA", "percentage": 100, "sri_code": "5"},
            {"name": "Retención Iva Venta de Periódicos y/o Revistas a Voceadores", "type": "IVA", "percentage": 100, "sri_code": "6"},
            {"name": "Retenciones en cero", "type": "IVA", "percentage": 0, "sri_code": "7"},
            {"name": "No procede retencion", "type": "IVA", "percentage": 0, "sri_code": "8"},
            {"name": "Retención del 10 del IVA", "type": "IVA", "percentage": 10, "sri_code": "9"},
            {"name": "Retención del 20 del IVA", "type": "IVA", "percentage": 20, "sri_code": "10"},
            {"name": "Retención del 50 del IVA", "type": "IVA", "percentage": 50, "sri_code": "11"},
            {"name": "PAGO NO RESIDENTES PRÉSTAMOS NO COMERCIALES PARTES RELAC (SIN DOMICILIO PARAÍS FISC/REG MEN)", "type": "IR", "percentage": 0, "sri_code": "5041"},
            {"name": "PAGO A NO RESIDENTES - PENSIONES", "type": "IR", "percentage": 0, "sri_code": "516"},
            {"name": "PAGOS CON TARJETA DE CREDITO", "type": "IR", "percentage": 0, "sri_code": "332G"},
            {"name": "HONORARIOS PROFESIONALES Y SERVICIOS RELACIONADOS CON EL TÍTULO PROFESIONAL", "type": "IR", "percentage": 10, "sri_code": "303"},
            {"name": "PAGO A NO RESIDENTES - INTERESES DE OTROS CRÉDITOS EXTERNOS", "type": "IR", "percentage": 0, "sri_code": "505E"},
            {"name": "PAGOS EN EL PAÍS POR TRANSPORTE DE PASAJEROS O TRANSPORTE INTERNACIONAL DE CARGA", "type": "IR", "percentage": 0, "sri_code": "332D"},
            {"name": "PRÉSTAMOS ACCIONISTAS, BENEFICIARIOS O PARTÍCIPES RESIDENTES O ESTABLECIDOS EN ECUADOR", "type": "IR", "percentage": 25, "sri_code": "325A"},
            {"name": "SERVICIO PREDOMINA MANO DE OBRA", "type": "IR", "percentage": 2, "sri_code": "307"},
            {"name": "DIVIDENDOS A NO RESIDENTES SIN INFORMAR COMPOSICIÓN SOCIETARIA", "type": "IR", "percentage": 0, "sri_code": "504B"},
            {"name": "RENDIMIENTOS FINANCIEROS: OPERACIONES DE REPORTO - REPOS", "type": "IR", "percentage": 2, "sri_code": "323F"},
            {"name": "DIVIDENDOS A SOCIEDADES CON BENEFICIARIO EFECTIVO PERSONA NATURAL RESIDENTE ECUADOR", "type": "IR", "percentage": 0, "sri_code": "504A"},
            {"name": "PAGOS/CRÉDITOS EFECTUADOS POR BCE Y DEPÓSITOS CENTRALIZADOS VALORES EN CALIDAD INTERMEDIARIOS", "type": "IR", "percentage": 1, "sri_code": "324C"},
            {"name": "CÁNONES, DERECHOS AUTOR, MARCAS, PATENTES SEGÚN CÓDIGO INGENIOS - PAGO P. NATURALES", "type": "IR", "percentage": 10, "sri_code": "314B"},
            {"name": "PAGOS A DEPORTISTAS, ENTRENADORES Y MIEMBROS CUERPO TÉCNICO POR SUS ACTIVIDADES", "type": "IR", "percentage": 8, "sri_code": "304C"},
        ]

        # 3. Insertar registros
        count = 0
        for data in retention_types_data:
            # Verificar si ya existe para evitar duplicados
            stmt = select(RetentionType).where(
                RetentionType.company_id == company.id,
                RetentionType.sri_code == data["sri_code"]
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                print(f"El tipo de retención {data['sri_code']} ({data['name']}) ya existe, actualizando...")
                for key, value in data.items():
                    setattr(existing, key, value)
            else:
                print(f"Creando tipo de retención {data['sri_code']} - {data['name']}")
                new_type = RetentionType(
                    company_id=company.id,
                    **data
                )
                session.add(new_type)
                count += 1
        
        await session.commit()
        print(f"Proceso completado. {count} nuevos tipos de retención insertados.")


if __name__ == "__main__":
    asyncio.run(seed_retention_types())
