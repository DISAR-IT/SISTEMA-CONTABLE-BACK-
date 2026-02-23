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
        stmt = select(Company).where(Company.slug == "disar-ec")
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
            {"name": "OTRAS COMPRAS DE BIENES Y SERVICIOS NO SUJETAS A RETENCIÓN", "type": "IR", "percentage": 0, "sri_code": "332"},
            {"name": "PAGO A NO RESIDENTES - ARRENDAMIENTOS MERCANTIL INTERNACIONAL", "type": "IR", "percentage": 0, "sri_code": "520B"},
            {"name": "RENDIMIENTOS FINANCIEROS: DEPÓSITOS CTA. AHORROS SOCIEDADES", "type": "IR", "percentage": 2, "sri_code": "323B1"},
            {"name": "PAGOS A TRAVÉS DE LIQUIDACIÓN DE COMPRA (NIVEL CULTURAL O RUSTICIDAD)", "type": "IR", "percentage": 2, "sri_code": "311"},
            {"name": "RENDIMIENTOS FINANCIEROS PAGADOS A NATURALES Y SOCIEDADES (NO A IFIS)", "type": "IR", "percentage": 2, "sri_code": "323"},
            {"name": "RENDIMIENTOS FINANCIEROS: DEPÓSITO A PLAZO FIJO EXENTOS", "type": "IR", "percentage": 0, "sri_code": "323E2"},
            {"name": "DIVIDENDOS EN ACCIONES (CAPITALIZACIÓN DE UTILIDADES)", "type": "IR", "percentage": 0, "sri_code": "331"},
            {"name": "PAGO NO RESID - EMPRESAS TRANSPORTE MARÍTIMO/AÉREO Y PESQUERAS ALTA MAR POR ACTIVIDAD", "type": "IR", "percentage": 0, "sri_code": "520E"},
            {"name": "RENDIMIENTOS FINANCIEROS: INVERSIONES EN TÍTULOS VALORES EN RENTA FIJA GRAVADOS", "type": "IR", "percentage": 2, "sri_code": "323M"},
            {"name": "PAGO A NO RESIDENTES - SEGUROS Y REASEGUROS (PRIMAS Y CESIONES)", "type": "IR", "percentage": 0, "sri_code": "523A"},
            {"name": "PAGO A NO RESIDENTES - ENAJENACIÓN DE DERECHOS REPRESENTATIVOS DE CAPITAL Y OTROS DERECHOS", "type": "IR", "percentage": 0, "sri_code": "521"},
            {"name": "PAGO AL EXTERIOR - OTROS INTERESES Y RENDIMIENTOS FINANCIEROS", "type": "IR", "percentage": 0, "sri_code": "505F"},
            {"name": "UTILIZACIÓN/APROVECHAMIENTO IMAGEN O RENOMBRE (NATURALES, SOCIEDADES, INFLUENCERS)", "type": "IR", "percentage": 10, "sri_code": "308"},
            {"name": "COMISIONES A SOCIEDADES NACIONALES/EXTRANJERAS Y ESTABLECIMIENTOS PERMANENTES EN EL PAÍS", "type": "IR", "percentage": 3, "sri_code": "3482"},
            {"name": "RECEPCIÓN DE BOTELLAS PLÁSTICAS no RETORNABLES DE PET", "type": "IR", "percentage": 2, "sri_code": "343C"},
            {"name": "RETENCIÓN A CARGO DEL PROPIO SUJETO PASIVO POR LA COMERCIALIZACIÓN DE PRODUCTOS FORESTALES", "type": "IR", "percentage": 0, "sri_code": "346D"},
            {"name": "RENDIMIENTOS FINANCIEROS: DEPÓSITO A PLAZO FIJO GRAVADOS", "type": "IR", "percentage": 2, "sri_code": "323E"},
            {"name": "PAGO NO RESIDENTES - PRÉSTAMOS NO COMERCIALES PARTES RELAC (DOMICILIO PARAÍS FISC/REG MEN)", "type": "IR", "percentage": 0, "sri_code": "504J"},
            {"name": "PAGO A NO RESIDENTES - INTERESES DE CRÉDITOS DE INSTITUCIONES FINANCIERAS DEL EXTERIOR", "type": "IR", "percentage": 0, "sri_code": "505A"},
            {"name": "INVERSIONES ENTRE INSTITUCIONES DEL SISTEMA FINANCIERO Y ENTIDADES ECONOMÍA POPULAR Y SOLIDARIA", "type": "IR", "percentage": 1, "sri_code": "324B"},
            {"name": "COMPRAS AL PRODUCTOR: ORIGEN BIOACUÁTICO, FORESTAL Y DESCRITOS ART.27.1 LRTI", "type": "IR", "percentage": 1, "sri_code": "312A"},
            {"name": "COMPRA DE BIENES INMUEBLES", "type": "IR", "percentage": 0, "sri_code": "332B"},
            {"name": "PAGO A NO RESIDENTES - RENTAS INMOBILIARIAS", "type": "IR", "percentage": 0, "sri_code": "500"},
            {"name": "PAGO NO RESIDENTES - ANTICIPO DIVIDENDOS (PARAÍSOS FISCALES O REGÍMENES MENOR IMPOSICIÓN)", "type": "IR", "percentage": 0, "sri_code": "504F"},
            {"name": "RENDIMIENTOS FINANCIEROS: INVERSIONES EN TÍTULOS VALORES EN RENTA FIJA EXENTOS", "type": "IR", "percentage": 0, "sri_code": "323N"},
            {"name": "PAGO NO RESID - ARTISTAS Y RELACIONADOS A ESPECTÁCULOS ARTÍSTICOS/CULTURALES EN ECUADOR", "type": "IR", "percentage": 0, "sri_code": "515"},
            {"name": "CÁNONES, DERECHOS DE AUTOR, MARCAS, PATENTES Y SIMILARES ACUERDO CÓDIGO INGENIOS (COESCCI)", "type": "IR", "percentage": 10, "sri_code": "314D"},
            {"name": "PAGOS A ARTISTAS POR SUS ACTIVIDADES EJERCIDAS COMO TALES", "type": "IR", "percentage": 8, "sri_code": "304D"},
            {"name": "ARRENDAMIENTO BIENES INMUEBLES", "type": "IR", "percentage": 10, "sri_code": "320"},
            {"name": "PAGO AL EXTERIOR - INTERESES DE CRÉDITOS DE GOBIERNO A GOBIERNO", "type": "IR", "percentage": 0, "sri_code": "505B"},
            {"name": "COMISIONES Y SERVICIOS DONDE PREDOMINA INTELECTO NO RELACIONADOS CON TÍTULO PROFESIONAL", "type": "IR", "percentage": 10, "sri_code": "304A"},
            {"name": "PAGO A NO RESIDENTES - RENDIMIENTOS FINANCIEROS", "type": "IR", "percentage": 0, "sri_code": "505"},
            {"name": "OTRAS GANANCIAS DE CAPITAL DISTINTAS DE ENAJENACIÓN DE DERECHOS REPRESENTATIVOS DE CAPITAL", "type": "IR", "percentage": 0, "sri_code": "346A"},
            {"name": "DIVIDENDOS RESID/ESTABL PARAÍSOS FISC O REG MENOR IMPOSIC CON BENEFICIARIO PN RESID ECU", "type": "IR", "percentage": 0, "sri_code": "504C"},
            {"name": "INTERESES CRÉDITO ENTRE INSTIT SIST FINANCIERO Y ENTID ECONOMÍA POPULAR/SOLIDARIA", "type": "IR", "percentage": 1, "sri_code": "324A"},
            {"name": "AUTORRETENCIONES SOCIEDADES GRANDES CONTRIBUYENTES", "type": "IR", "percentage": 0, "sri_code": "3481"},
            {"name": "VALORES ENTREGADOS POR LAS COOPERATIVAS DE TRANSPORTE A SUS SOCIOS", "type": "IR", "percentage": 0, "sri_code": "332E"},
            {"name": "INTERESES Y RENDIMIENTOS FINANCIEROS PAGADOS A BANCOS Y ENTIDADES CONTROLADAS POR SEPS", "type": "IR", "percentage": 0, "sri_code": "323O"},
            {"name": "PAGO AL EXTERIOR - INTERESES POR FINANCIAMIENTO DE PROVEEDORES EXTERNOS", "type": "IR", "percentage": 0, "sri_code": "505D"},
            {"name": "PAGO A NO RESIDENTES - DEPORTISTA", "type": "IR", "percentage": 0, "sri_code": "513A"},
            {"name": "PAGO A NO RESIDENTES - PARTICIPACIÓN DE CONSEJEROS", "type": "IR", "percentage": 0, "sri_code": "514"},
            {"name": "PAGO NO RESIDENTES - ANTICIPO DIVIDENDOS (FUERA DE PARAÍSOS FISCALES/REG MENOR IMPOSIC)", "type": "IR", "percentage": 0, "sri_code": "504E"},
            {"name": "OTRAS RETENCIONES APLICABLES EL 1%", "type": "IR", "percentage": 1, "sri_code": "343"},
            {"name": "REGALÍAS FRANQUICIAS ACUERDO CÓDIGO INGENIOS (COESCCI) - PAGO A SOCIEDADES", "type": "IR", "percentage": 10, "sri_code": "314C"},
            {"name": "COMPRAS COMERCIALIZADOR: ORIGEN BIOACUÁTICO, FORESTAL Y DESCRITOS ART.27.1 LRTI", "type": "IR", "percentage": 1.75, "sri_code": "312C"},
            {"name": "RENDIMIENTOS FINANCIEROS: OBLIGACIONES", "type": "IR", "percentage": 2, "sri_code": "323H"},
            {"name": "OTROS INTERESES Y RENDIMIENTOS FINANCIEROS GRAVADOS", "type": "IR", "percentage": 2, "sri_code": "323Q"},
            {"name": "PAGO NO RESID - DIVIDENDOS FIDEICOMISOS DOMICIL PARAÍSOS FISC/REG MENOR IMPOSIC", "type": "IR", "percentage": 0, "sri_code": "504D"},
            {"name": "PAGO AL EXTERIOR - INTERESES DE CRÉDITOS DE ORGANISMOS MULTILATERALES", "type": "IR", "percentage": 0, "sri_code": "505C"},
            {"name": "CONTRAPRESTACIÓN ENAJENACIÓN DERECHOS CAPITAL/OTROS NO COTIZADOS EN BOLSA ECUADOR", "type": "IR", "percentage": 1, "sri_code": "334"},
            {"name": "ENERGÍA ELECTRICA", "type": "IR", "percentage": 0, "sri_code": "343A"},
            {"name": "IR ÚNICO SOBRE INGRESOS PERCIBIDOS POR OPERADORES DE PRONÓSTICOS DEPORTIVOS", "type": "IR", "percentage": 15, "sri_code": "3480"},
            {"name": "PAGO A NO RESIDENTES - REGALÍAS POR CONCEPTO DE FRANQUICIAS", "type": "IR", "percentage": 0, "sri_code": "509A"},
            {"name": "SEGUROS Y REASEGUROS (PRIMAS Y CESIONES)", "type": "IR", "percentage": 1, "sri_code": "322"},
            {"name": "PAGO A NO RESIDENTES - POR LAS AGENCIAS INTERNACIONALES DE PRENSA", "type": "IR", "percentage": 0, "sri_code": "520F"},
            {"name": "INGRESOS DEL TRABAJO EN RELACIÓN DE DEPENDENCIA", "type": "IR", "percentage": 0, "sri_code": "302"},
            {"name": "OTRAS RETENCIONES APLICABLES EL 2,75%", "type": "IR", "percentage": 2.75, "sri_code": "3440"},
            {"name": "OTRAS RETENCIONES APLICABLES A OTROS PORCENTAJES", "type": "IR", "percentage": 0, "sri_code": "346"},
            {"name": "RETENCIÓN PROPIO SUJETO PASIVO POR PRODUCCIÓN/COMERCIALIZACIÓN MINERALES Y OTROS", "type": "IR", "percentage": 0, "sri_code": "346C"},
            {"name": "PAGO AL EXTERIOR TARJETA DE CRÉDITO REPORTADA POR LA EMISORA DE TARJETA DE CRÉDITO, SOLO RECAP", "type": "IR", "percentage": 0, "sri_code": "332H"},
            {"name": "PAGO A NO RESIDENTES - SERVICIOS PROFESIONALES DEPENDIENTES", "type": "IR", "percentage": 0, "sri_code": "512"},
            {"name": "DIVIDENDOS DISTRIBUIDOS A FIDEICOMISOS RESIDENTES", "type": "IR", "percentage": 0, "sri_code": "329"},
            {"name": "REGALÍAS FRANQUICIAS ACUERDO CÓDIGO INGENIOS (COESCCI) - PAGO A PERSONAS NATURALES", "type": "IR", "percentage": 10, "sri_code": "314A"},
            {"name": "INTERESES PAGADOS POR ENTIDADES DEL SECTOR PÚBLICO A FAVOR DE SUJETOS PASIVOS", "type": "IR", "percentage": 2, "sri_code": "323P"},
            {"name": "PAGO A NO RESIDENTES - ESTUDIANTES", "type": "IR", "percentage": 0, "sri_code": "519"},
            {"name": "LOTERÍAS, RIFAS, PRONÓSTICOS DEPORTIVOS, APUESTAS Y SIMILARES", "type": "IR", "percentage": 15, "sri_code": "335"},
            {"name": "OTRAS AUTORRETENCIONES (INCISO 1 Y 2 ART.92.1 RLRTI)", "type": "IR", "percentage": 0, "sri_code": "350"},
            {"name": "RENDIMIENTOS FINANCIEROS: DEPÓSITOS CTA. CORRIENTE", "type": "IR", "percentage": 2, "sri_code": "323A"},
            {"name": "PAGO LOCAL TARJETA CRÉDITO/DÉBITO REPORTADA EMISORA TARJETA/ENTIDADES SIST FINANCIERO", "type": "IR", "percentage": 2, "sri_code": "344A"},
            {"name": "TRANSPORTE PÚBLICO DE PASAJEROS", "type": "IR", "percentage": 0, "sri_code": "332C"},
            {"name": "VENTA DE COMBUSTIBLES A COMERCIALIZADORAS", "type": "IR", "percentage": 0.20, "sri_code": "336"},
            {"name": "RENDIMIENTOS FINANCIEROS: BONOS CONVERTIBLE EN ACCIONES", "type": "IR", "percentage": 2, "sri_code": "323I"},
            {"name": "PAGO NO RESIDENTES - PRÉSTAMOS ACCIONISTAS/BENEFICIARIOS (FUERA PARAÍS FISC/REG MEN)", "type": "IR", "percentage": 0, "sri_code": "504G"},
            {"name": "DONACIONES EN DINERO - IMPUESTO A LAS DONACIONES", "type": "IR", "percentage": 0, "sri_code": "525"},
            {"name": "PAGOS A NOTARIOS Y REGISTRADORES PROPIEDAD/MERCANTIL POR SUS ACTIVIDADES", "type": "IR", "percentage": 10, "sri_code": "304B"},
            {"name": "DIVIDENDOS DISTRIBUIDOS A SOCIEDADES RESIDENTES", "type": "IR", "percentage": 0, "sri_code": "328"},
            {"name": "TRANSFERENCIA DE BIENES MUEBLES DE NATURALEZA CORPORAL", "type": "IR", "percentage": 1.75, "sri_code": "312"},
            {"name": "PAGOS/CRÉDITOS EFECTUADOS POR EL BCE Y DEPÓSITOS CENTRALIZADOS VALORES - INTERMEDIARIOS", "type": "IR", "percentage": 2, "sri_code": "323S"},
            {"name": "PAGO A NO RESIDENTES - SERVICIOS PROFESIONALES INDEPENDIENTES", "type": "IR", "percentage": 0, "sri_code": "511"},
            {"name": "RENDIMIENTOS FINANCIEROS ORIGINADOS EN LA DEUDA PÚBLICA ECUATORIANA", "type": "IR", "percentage": 0, "sri_code": "323T"},
            {"name": "PAGO NO RESID - COMISIONES POR EXPORTACIONES Y POR PROMOCIÓN DE TURISMO RECEPTIVO", "type": "IR", "percentage": 0, "sri_code": "520D"},
            {"name": "PAGO A NO RESIDENTES- FUNCIONES PÚBLICAS", "type": "IR", "percentage": 0, "sri_code": "518"},
            {"name": "PAGO A NO RESIDENTES - BENEFICIOS/SERVICIOS EMPRESARIALES", "type": "IR", "percentage": 0, "sri_code": "501"},
            {"name": "PAGO NO RESID DIVIDENDOS DISTRIB A PerNat/SOCIED SIN BENEFICIARIO PN RESID ECU", "type": "IR", "percentage": 0, "sri_code": "504"},
            {"name": "IMPUESTO ÚNICO A LA EXPORTACIÓN DE BANANO", "type": "IR", "percentage": 3, "sri_code": "340"},
            {"name": "PAGO NO RESID - CONTRATOS FLETAMENTO NAVES EN TRANSPORTE AÉREO/MARÍTIMO INTERNACIONAL", "type": "IR", "percentage": 0, "sri_code": "520G"},
            {"name": "HONORARIOS Y DEMÁS PAGOS POR SERVICIOS DE DOCENCIA", "type": "IR", "percentage": 10, "sri_code": "304E"},
            {"name": "DIVIDENDOS DISTRIBUIDOS A PERSONAS NATURALES RESIDENTES", "type": "IR", "percentage": 0, "sri_code": "327"},
            {"name": "COMPRAVENTA DE DIVISAS DISTINTAS AL DÓLAR DE LOS ESTADOS UNIDOS DE AMÉRICA", "type": "IR", "percentage": 0, "sri_code": "332F"},
            {"name": "PAGO A NO RESIDENTES - NAVEGACIÓN MARÍTIMA Y/O AÉREA", "type": "IR", "percentage": 0, "sri_code": "503"},
            {"name": "PAGO A NO RESIDENTES - SERVICIOS TÉCNICOS, ADMINISTRATIVOS O DE CONSULTORÍA Y REGALÍAS", "type": "IR", "percentage": 0, "sri_code": "501A"},
            {"name": "PAGO AL EXTERIOR - CÁNONES, DERECHOS DE AUTOR, MARCAS, PATENTES Y SIMILARES", "type": "IR", "percentage": 0, "sri_code": "509"},
            {"name": "SERVICIOS PRESTADOS POR MEDIOS DE COMUNICACIÓN Y AGENCIAS DE PUBLICIDAD", "type": "IR", "percentage": 2.75, "sri_code": "309"},
            {"name": "CONSTRUCCIÓN OBRA MATERIAL INMUEBLE, URBANIZACIÓN, LOTIZACIÓN O ACTIVIDADES SIMILARES", "type": "IR", "percentage": 1.75, "sri_code": "343B"},
            {"name": "SERVICIOS PREDOMINA EL INTELECTO NO RELACIONADOS CON EL TÍTULO PROFESIONAL", "type": "IR", "percentage": 10, "sri_code": "304"},
            {"name": "PAGO NO RESIDENTES - PRÉSTAMOS ACCIONISTAS/BENEFICIARIOS (DOMICILIO PARAÍS FISC/REG MEN)", "type": "IR", "percentage": 0, "sri_code": "504H"},
            {"name": "RENDIMIENTOS FINANCIEROS ORIGINADOS EN TÍTULOS OBLIGACIONES 360 DÍAS+ FINANCIAMIENTO", "type": "IR", "percentage": 0, "sri_code": "323U"},
            {"name": "DIVIDENDOS EXENTOS (POR NO LLEGAR A FRANJA EXENTA O BENEFICIO DE OTRAS LEYES)", "type": "IR", "percentage": 0, "sri_code": "3250"},
            {"name": "INVERSIONES (CAPTACIONES) RENDIMIENTOS DISTINTOS DE AQUELLOS PAGADOS A IFIS", "type": "IR", "percentage": 2, "sri_code": "323G"},
            {"name": "PAGO NO RESIDENTES - PAGO A PROVEEDORES DE SERVICIOS HOTELEROS Y TURÍSTICOS EN EL EXTERIOR", "type": "IR", "percentage": 0, "sri_code": "520A"},
            {"name": "ANTICIPO DIVIDENDOS", "type": "IR", "percentage": 25, "sri_code": "325"},
            {"name": "OTROS INTERESES Y RENDIMIENTOS FINANCIEROS EXENTOS", "type": "IR", "percentage": 0, "sri_code": "323R"},
            {"name": "VENTA DE COMBUSTIBLES A DISTRIBUIDORES", "type": "IR", "percentage": 0.30, "sri_code": "337"},
            {"name": "SERVICIOS PROFESIONALES PRESTADOS POR SOCIEDADES RESIDENTES", "type": "IR", "percentage": 3, "sri_code": "303A"},
            {"name": "PAGO A TRAVÉS DE CONVENIO DE DEBITO (CLIENTES IFIS)", "type": "IR", "percentage": 0, "sri_code": "332I"},
            {"name": "PRODUCCIÓN Y VENTA LOCAL DE BANANO PRODUCIDO O NO POR EL MISMO SUJETO PASIVO", "type": "IR", "percentage": 0, "sri_code": "338"},
            {"name": "DIVIDENDOS DISTRIBUIDOS CORRESPONDIENTES A IR ÚNICO ESTABLECIDO EN ART. 27 LRTI", "type": "IR", "percentage": 0, "sri_code": "326"},
            {"name": "DONACIONES EN DINERO -IMPUESTO A LA DONACIONES", "type": "IR", "percentage": 0, "sri_code": "346B"},
            {"name": "ADQUISICIÓN DE SUSTANCIAS MINERALES DENTRO DEL TERRITORIO NACIONAL", "type": "IR", "percentage": 2, "sri_code": "344B"},
            {"name": "GANANCIA ENAJENACIÓN DERECHOS CAPITAL/OTROS QUE SE COTICEN EN BOLSA VALORES ECUADOR", "type": "IR", "percentage": 10, "sri_code": "333"},
            {"name": "SERVICIO DE TRANSPORTE PRIVADO DE PASAJEROS O TRANSPORTE PÚBLICO O PRIVADO DE CARGA", "type": "IR", "percentage": 1, "sri_code": "310"},
            {"name": "PAGO A NO RESIDENTES- REEMBOLSO DE GASTOS", "type": "IR", "percentage": 0, "sri_code": "517"},
            {"name": "PAGO NO RESID - OTRAS GANANCIAS CAPITAL DISTINTAS ENAJENACIÓN DERECHOS CAPITAL", "type": "IR", "percentage": 0, "sri_code": "510"},
            {"name": "CUOTAS DE ARRENDAMIENTO MERCANTIL (PRESTADO POR SOCIEDADES), INCLUSIVE LA DE OPCIÓN DE COMPRA", "type": "IR", "percentage": 2, "sri_code": "319"},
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
