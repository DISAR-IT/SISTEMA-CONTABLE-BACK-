#!/usr/bin/env python3
"""
Script para crear el plan de cuentas completo para TechCorp
Basado en la estructura jerárquica del plan de cuentas proporcionado
"""

import asyncio
from app.core.database import AsyncSessionLocal
from app.models.accounting import Account, AccountType
from sqlalchemy import select


def get_parent_code(code: str) -> str:
    """Obtener el código padre basándose en la estructura jerárquica"""
    if not code or code.count('.') == 0:
        return None
    
    # Remover el último segmento
    parts = code.rstrip('.').split('.')
    if len(parts) <= 1:
        return None
    
    # Reconstruir el código padre
    parent_parts = parts[:-1]
    parent_code = '.'.join(parent_parts)
    
    # Si el código termina con punto, el padre también debería terminar con punto
    if code.endswith('.'):
        parent_code += '.'
    
    return parent_code


def determine_account_type(name: str, code: str) -> AccountType:
    """Determinar el tipo de cuenta basándose en el nombre y código"""
    name_upper = name.upper()
    code_start = code.split('.')[0] if code else ''
    
    # Por código
    if code_start == '1':
        return AccountType.ASSET
    elif code_start == '2':
        return AccountType.LIABILITY
    elif code_start == '3':
        return AccountType.EQUITY
    elif code_start == '4':
        return AccountType.INCOME
    elif code_start == '5':
        return AccountType.EXPENSE
    
    # Por nombre como fallback
    if 'ACTIVO' in name_upper:
        return AccountType.ASSET
    elif 'PASIVO' in name_upper:
        return AccountType.LIABILITY
    elif 'PATRIMONIO' in name_upper or 'CAPITAL' in name_upper or 'RESERVA' in name_upper or 'UTILIDAD' in name_upper or 'GANANCIA' in name_upper or 'PERDIDA' in name_upper:
        return AccountType.EQUITY
    elif 'INGRESO' in name_upper or 'VENTA' in name_upper:
        return AccountType.INCOME
    elif 'COSTO' in name_upper or 'GASTO' in name_upper:
        return AccountType.EXPENSE
    
    return AccountType.ASSET  # Default


async def seed_chart_of_accounts():
    """Crear el plan de cuentas completo para TechCorp"""
    
    async with AsyncSessionLocal() as session:
        # Buscar la empresa TechCorp
        from app.models.company import Company
        result = await session.execute(
            select(Company).where(Company.slug == "disar-ec")
        )
        techcorp = result.scalar_one_or_none()
        
        if not techcorp:
            print("❌ No se encontró la empresa TechCorp")
            return
        
        print(f"📊 Creando plan de cuentas para: {techcorp.name}")
        
        # Datos del plan de cuentas - estructura: (code, name, code_sri)
        # El code_sri será el mismo código sin puntos finales
        accounts_raw = [
            ("1.", "ACTIVO", None),
            ("1.01.", "ACTIVO CORRIENTE", None),
            ("1.01.01.", "EFECTIVO Y EQUIVALENTES DE EFECTIVO", None),
            ("1.01.01.01", "CAJA", "311"),
            ("1.01.01.02", "CAJA CHICA MARIA", "311"),
            ("1.01.01.04", "B.Banecuador Cta Cte 3001245866", "311"),
            ("1.01.01.05", "B.Pacifico Cta 07785135", "311"),
            ("1.01.01.06", "B.Internacional Cta Cte 0800638421", "311"),
            ("1.01.01.07", "B.Machala Cta Cte", "311"),
            ("1.01.01.08", "B Bolivariano Cta Cte 5065016966", "311"),
            ("1.01.01.09", "Pichincha", None),
            ("1.01.01.18", "P-B.Banecuador Cta Cte 3001245866", None),
            ("1.01.01.19", "P-B.Pacifico Cta 07785135", None),
            ("1.01.01.20", "P-B.Internacional Cta Cte 0800638421", None),
            ("1.01.01.21", "P-B.Machala Cta Cte", None),
            ("1.01.01.22", "P-B Bolivariano Cta Cte 5065016966", None),
            ("1.01.02.", "ACTIVOS FINANCIEROS", None),
            ("1.01.02.01.", "ACTIVOS FINANCIEROS A VALOR RAZONABLE CON CAMBIOS", None),
            ("1.01.02.01.01", "RENTA VARIABLE", None),
            ("1.01.02.01.02", "RENTA FIJA", None),
            ("1.01.02.01.03", "DERIVADOS", None),
            ("1.01.02.02.", "ACTIVOS FINANCIEROS DISPONIBLES PARA LA VENTA", None),
            ("1.01.02.02.01", "RENTA VARIABLE", None),
            ("1.01.02.02.02", "RENTA FIJA", None),
            ("1.01.02.03.", "ACTIVOS FINANCIEROS MANTENIDOS HASTA EL VENCIMIENT", None),
            ("1.01.02.03.01", "RENTA VARIABLE", None),
            ("1.01.02.03.02", "RENTA FIJA", None),
            ("1.01.02.04.", "PROVISIÓN POR DETERIORO DE ACTIVOS FINANCIEROS", None),
            ("1.01.02.05.", "DOCUMENTOS Y CUENTAS POR COBRAR NO RELACIONADOS", None),
            ("1.01.02.05.01.", "DE ACTIVIDADES ORDINARIAS QUE GENEREN INTERESES", None),
            ("1.01.02.05.01.01", "CUENTAS Y DOCUMENTOS A COBRAR  A CLIENTES", "315"),
            ("1.01.02.05.01.02", "CUENTAS Y DOCUMENTOS A COBRAR  A TERCEROS", "315"),
            ("1.01.02.05.01.03", "CUENTAS Y DOCUMENTOS A COBRAR  A CLIENTES", "315"),
            ("1.01.02.05.02.", "DE ACTIVIDADES ORDINARIAS QUE NO GENEREN INTERESES", None),
            ("1.01.02.05.02.01", "CUENTAS Y DOCUMENTOS A COBRAR  A CLIENTES", None),
            ("1.01.02.05.02.02", "CUENTAS Y DOCUMENTOS A COBRAR  A TERCEROS", None),
            ("1.01.02.05.02.03", "CUENTAS POR COBRAR AL ORIGINADOR", None),
            ("1.01.02.05.02.04", "COMISIONES POR OPERACIONES  BURSÁTILES", None),
            ("1.01.02.05.02.05", "POR SERVICIOS BURSÁTILES - PUESTOS INACTIVOS", None),
            ("1.01.02.05.02.06", "OPERACIONES  EXTRABURSÁTILES", None),
            ("1.01.02.05.02.07", "CONTRATO DE UNDERWRITING", None),
            ("1.01.02.05.02.08", "POR  ADMINISTRACIÓN Y MANEJO DE PORTAFOLIOS DE TER", None),
            ("1.01.02.05.02.09", "POR ADMINISTRACIÓN Y MANEJO DE FONDOS ADMINISTRADO", None),
            ("1.01.02.05.02.10", "POR ADMINISTRACIÓN Y MANEJO DE NEGOCIOS FIDUCIARIO", None),
            ("1.01.02.05.02.11", "POR CUSTODIA Y CONSERVACIÓN DE VALORES MATERIALIZA", None),
            ("1.01.02.05.02.12", "POR CUSTODIA Y CONSERVACIÓN DE VALORES DESMATERIAL", None),
            ("1.01.02.05.02.13", "POR MANEJO DE LIBRO DE ACCIONES Y ACCIONISTAS", None),
            ("1.01.02.05.02.14", "POR ASESORÍA", None),
            ("1.01.02.05.02.15", "RENDIMIENTOS POR COBRAR DIVIDENDOS", None),
            ("1.01.02.05.02.16", "RENDIMIENTO POR COBRAR INTERESES", None),
            ("1.01.02.05.02.17", "DEUDORES POR INTERMEDIACIÓN DE VALORES", None),
            ("1.01.02.05.02.18", "ANTICIPO A COMITENTES", None),
            ("1.01.02.05.02.19", "ANTICIPO A CONSTRUCTOR POR AVANCE DE OBRA", None),
            ("1.01.02.05.02.20", "DERECHOS POR COMPROMISO DE RECOMPRA", None),
            ("1.01.02.05.02.25", "Ditec Refinanciamiento", "322"),
            ("1.01.02.05.02.26", "Wildantec", "322"),
            ("1.01.02.05.02.27", "Insat", "322"),
            ("1.01.02.05.03.", "ANTICIPO EMPLEADOS", None),
            ("1.01.02.05.03.01", "Jhon Dylan", "322"),
            ("1.01.02.05.03.02", "Esteban Andrango", "322"),
            ("1.01.02.05.03.03", "Wilson Araujo", "322"),
            ("1.01.02.05.03.04", "Juan Quilumba", "322"),
            ("1.01.02.05.03.05", "Bernal Rafael", "322"),
            ("1.01.02.05.03.06", "Justin Araujo", "322"),
            ("1.01.02.05.03.07", "Adrian Coronel", "322"),
            ("1.01.02.05.03.08", "Vinicio Guamialag", "322"),
            ("1.01.02.05.03.09", "Edgar Guillen", "322"),
            ("1.01.02.05.03.10", "Alex Correa", "322"),
            ("1.01.02.05.03.11", "Maria Alban", "322"),
            ("1.01.02.05.03.12", "Tatiana Vaca", "322"),
            ("1.01.02.05.03.13", "Alexis Ortiz", "322"),
            ("1.01.02.05.03.14", "Karina Tandalia", "322"),
            ("1.01.02.05.03.15", "Byron Guerrero", "322"),
            ("1.01.02.05.03.16", "Wiliam Fabara", "322"),
            ("1.01.02.05.03.17", "Tatiana Perez", "322"),
            ("1.01.02.05.03.18", "Andres Vasquez", "322"),
            ("1.01.02.05.03.19", "Cristian Perez", "322"),
            ("1.01.02.05.03.20", "Roberto Paucay", "322"),
            ("1.01.02.05.03.21", "Alex Alban", "322"),
            ("1.01.02.05.03.22", "Vinicio Lopez", "322"),
            ("1.01.02.05.03.23", "Stefania Morales", "322"),
            ("1.01.02.05.03.24", "Mery Vera", "322"),
            ("1.01.02.05.03.25", "Miguel Arcos", "322"),
            ("1.01.02.05.03.26", "Martin Abril", "322"),
            ("1.01.02.05.03.27", "Bono Gabriel Quilumba", "322"),
            ("1.01.02.05.03.28", "Bono Jhon Rumipamba", "322"),
            ("1.01.02.05.03.29", "Jhon Rumipamba Paz", "322"),
            ("1.01.02.05.04.", "ANTICIPO VENDEDORES", None),
            ("1.01.02.06.", "DOCUMENTOS Y CUENTAS POR COBRAR RELACIONADOS", None),
            ("1.01.02.06.01", "POR COBRAR A ACCIONISTAS", None),
            ("1.01.02.06.02", "POR COBRAR A COMPAÑÍAS RELACIONADAS", None),
            ("1.01.02.06.03", "POR COBRAR A CLIENTES", "315"),
            ("1.01.02.06.04", "OTRAS CUENTAS POR COBRAR RELACIONADAS", None),
            ("1.01.02.07.", "PROVISIÓN POR CUENTAS INCOBRABLES Y DETERIORO", None),
            ("1.01.03.", "INVENTARIOS", None),
            ("1.01.03.01", "INVENTARIOS DE MATERIA PRIMA", None),
            ("1.01.03.02", "INVENTARIOS DE PRODUCTOS EN PROCESO", "342"),
            ("1.01.03.03", "INVENTARIOS DE SUMINISTROS O MATERIALES A SER CONS", None),
            ("1.01.03.06", "INVENTARIOS DE PROD. TERM. Y MERCAD. EN ALMACÉN -", "342"),
            ("1.01.03.07", "MERCADERÍAS EN TRÁNSITO", "342"),
            ("1.01.03.08", "OBRAS EN CONSTRUCCION", None),
            ("1.01.03.09", "MERCADERIA POR ELABORAR", "342"),
            ("1.01.03.10", "MATERIALES O BIENES PARA LA CONSTRUCCION", None),
            ("1.01.03.11", "INVENTARIOS REPUESTOS, HERRAMIENTAS Y ACCESORIOS", None),
            ("1.01.03.12", "OTROS INVENTARIOS", None),
            ("1.01.03.13", "(-) PROVISIÓN POR VALOR NETO DE REALIZACIÓN Y OTRA", None),
            ("1.01.03.14", "INVENTARIOS DE PROD. TERM. Y MERCAD. EN ALMACÉN -", None),
            ("1.01.04.", "SERVICIOS Y OTROS PAGOS ANTICIPADOS", None),
            ("1.01.04.01", "SEGUROS PAGADOS POR ANTICIPADO", None),
            ("1.01.04.02", "ARRIENDOS PAGADOS POR ANTICIPADO", None),
            ("1.01.04.03", "ANTICIPOS A PROVEEDORES", None),
            ("1.01.04.04", "OTROS ANTICIPOS ENTREGADOS", None),
            ("1.01.04.05", "DEVOLUCION 2024", None),
            ("1.01.04.06", "INTERESES DIFERIDOS", "360"),
            ("1.01.04.07", "DEVOLUCION 2024", "360"),
            ("1.01.04.08", "GASTOS DE CONSTITUCION DE EMPRESA", None),
            ("1.01.05.", "ACTIVOS POR IMPUESTOS CORRIENTES", None),
            ("1.01.05.01", "IVA EN COMPRAS (IVA 15%)", "336"),
            ("1.01.05.02", "CRÉ TRIB A FAVOR DE LA EMPRESA( IVA.)", "336"),
            ("1.01.05.03", "CRÉ TRIB A FAVOR DE LA EMPRESA (IVA 5%)", "336"),
            ("1.01.05.04", "CRÉ TRIB A FAVOR DE LA EMPRESA IVA", "336"),
            ("1.01.05.05", "CRÉ TRIB A FAVOR DE LA EMPRESA ( 1%.)", "337"),
            ("1.01.05.07", "CRÉ TRIB A FAVOR DE LA EMPRESA ( 1.75%.)", "337"),
            ("1.01.05.08", "CRÉ TRIB A FAVOR DE LA EMPRESA ( 2.75%.)", "337"),
            ("1.01.06.", "ACTIVOS CORRIENTES MANTENIDOS PARA LA VENTA Y OPER", None),
            ("1.01.07.", "CONSTRUCCIONES EN PROCESO (NIC 11 Y SECC.23 PYMES)", None),
            ("1.01.08.", "OTROS ACTIVOS CORRIENTES", None),
            ("1.02.", "ACTIVOS NO CORRIENTES", None),
            ("1.02.01.", "PROPIEDAD, PLANTA Y EQUIPO", None),
            ("1.02.01.01", "TERRENOS", None),
            ("1.02.01.02", "EDIFICIOS", None),
            ("1.02.01.03", "CONSTRUCCIONES EN CURSO", None),
            ("1.02.01.04", "INSTALACIONES", None),
            ("1.02.01.05", "MUEBLES Y ENSERES", None),
            ("1.02.01.06", "MAQUINARIA Y EQUIPO", None),
            ("1.02.01.07", "NAVES, AEREONAVES, BARCAZAS Y SIMILARES", None),
            ("1.02.01.08", "EQUIPO DE COMPUTACIÓN", None),
            ("1.02.01.09", "VEHÍCULOS, EQUIPOS DE TRASPORTE Y EQUIPO CAMINERO", None),
            ("1.02.01.10", "OTROS PROPIEDADES, PLANTA Y EQUIPO", None),
            ("1.02.01.11", "REPUESTOS Y HERRAMIENTAS", None),
            ("1.02.01.12", "(-) DEPRECIACIÓN ACUMULADA PROPIEDADES, PLANTA Y E", None),
            ("1.02.01.13", "(-) DETERIORO  ACUMULADO DE PROPIEDADES, PLANTA Y", None),
            ("1.02.01.14", "ACTIVOS DE EXPLORACION Y EXPLOTACION", None),
            ("1.02.02.", "PROPIEDADES DE INVERSIÓN", None),
            ("1.02.03.", "ACTIVOS BIOLOGICOS", None),
            ("1.02.04.", "ACTIVO INTANGIBLE", None),
            ("1.02.05.", "ACTIVOS POR IMPUESTOS DIFERIDOS", None),
            ("1.02.06.", "ACTIVOS FINANCIEROS NO CORRIENTES", None),
            ("1.02.07.", "ACTIVOS ADQUIRIDOS EN ARRENDAMIENTO FINANCIERO", None),
            ("1.02.08.", "OTROS ACTIVOS NO CORRIENTES", None),
            ("2.", "PASIVO", None),
            ("2.01.", "PASIVO CORRIENTE", None),
            ("2.01.01", "PASIVOS FINANCIEROS A VALOR RAZONABLE CON CAMBIOS", None),
            ("2.01.02", "PASIVOS POR CONTRATOS DE ARRENDAMIENTO FINANCIEROS", None),
            ("2.01.03.", "CUENTAS Y DOCUMENTOS POR PAGAR", None),
            ("2.01.03.01.", "LOCALES", None),
            ("2.01.03.01.01", "PRÉSTAMOS", None),
            ("2.01.03.01.02", "PROVEEDORES", "513"),
            ("2.01.03.01.03", "OTRAS", None),
            ("2.01.03.01.04", "TARJETA DE CREDITO POR PAGAR", "521"),
            ("2.01.03.01.05", "CHEQUES DEVUELTOS PROVEEDORES", None),
            ("2.01.03.02", "DEL EXTERIOR", None),
            ("2.01.04.", "OBLIGACIONES CON INSTITUCIONES FINANCIERAS", None),
            ("2.01.04.01", "LOCALES", None),
            ("2.01.04.02", "DEL EXTERIOR", None),
            ("2.01.04.03", "Prestamo Banco Pichincha", "525"),
            ("2.01.04.04", "Int. Bco Pichicnha", "525"),
            ("2.01.04.05", "Prestamo Bco Bolivariano", "525"),
            ("2.01.04.06", "Int. Bco Bolivariano", "525"),
            ("2.01.04.07", "Prestamo Banco Pacifico", "525"),
            ("2.01.04.08", "Int. Bco Pacifico", "525"),
            ("2.01.05.", "PROVISIONES", None),
            ("2.01.05.01", "LOCALES", None),
            ("2.01.05.02", "DEL EXTERIOR", None),
            ("2.01.06.", "PORCIÓN CORRIENTE DE VALORES EMITIDOS", None),
            ("2.01.06.01", "OBLIGACIONES", None),
            ("2.01.06.02", "PAPEL COMERCIAL", None),
            ("2.01.06.03", "VALORES DE TITULARIZACIÓN", None),
            ("2.01.06.04", "OTROS", None),
            ("2.01.06.05", "INTERESES POR PAGAR", None),
            ("2.01.07.", "OTRAS OBLIGACIONES CORRIENTES", None),
            ("2.01.07.01", "CON LA ADMINISTRACIÓN TRIBUTARIA SRI POR PAGAR", None),
            ("2.01.07.02", "IMPUESTO A LA RENTA POR PAGAR DEL EJERCICIO", None),
            ("2.01.07.03", "CON EL IESS", "534"),
            ("2.01.07.04", "POR BENEFICIOS DE LEY A EMPLEADOS", "536"),
            ("2.01.07.05", "PARTICIPACIÓN TRABAJADORES POR PAGAR DEL EJERCICIO", "533"),
            ("2.01.07.06", "DIVIDENDOS POR PAGAR", None),
            ("2.01.07.07", "OTROS", None),
            ("2.01.07.08", "DEPOSITOS POR AVERIGUAR", "549"),
            ("2.01.07.09", "DECIMO TERCERO POR PAGAR", "536"),
            ("2.01.07.10", "DECIMO CUARTO POR PAGAR", "536"),
            ("2.01.07.11", "VACACIONES POR PAGAR", "536"),
            ("2.01.07.12", "FONDOS DE RESERVA POR PAGAR", "536"),
            ("2.01.07.13", "IVA EN VENTAS 15%", "549"),
            ("2.01.07.14", "IVA EN VENTAS 0%", "549"),
            ("2.01.07.15", "EN RELACION DE DEPENDENCIA QUE SUPERA O NO", "549"),
            ("2.01.07.16", "HONORARIOS PROFESIONALES 10%", "549"),
            ("2.01.07.17", "PREDOMINA MANO DE OBRA 2%", "549"),
            ("2.01.07.18", "ENTRE SOCIEDADES 2%", "549"),
            ("2.01.07.19", "PUBLICIDAD Y COMUNICACION 1%", "549"),
            ("2.01.07.20", "TRANSPORTE PRIVADO DE PASAJEROS 1%", "549"),
            ("2.01.07.21", "ARRENDAMIENTO DE BIENES MUEBLES 10%", "549"),
            ("2.01.07.22", "SEGUROS Y REASEGUROS .1%", "549"),
            ("2.01.07.23", "APLICABLES AL 1.75%", "549"),
            ("2.01.07.24", "APLICABLES AL 2.75%", "549"),
            ("2.01.07.25", "APLICABLES AL 8%", "549"),
            ("2.01.07.26", "APLICABLES AL 25%", "549"),
            ("2.01.07.27", "PAGOS  DE BIENES Y SERVICIOS NO SUJETAS A RETENCI", "549"),
            ("2.01.07.28", "CONVENIO DE DEBITO O RECAUDACION", "549"),
            ("2.01.07.29", "PAGO CON TARJETA DE CREDITO", "549"),
            ("2.01.07.30", "TRASNF. DE BIENES MUEBLES DE NATUR. CORPORAL", "549"),
            ("2.01.07.31", "RETENCIONES DEL 30%", "549"),
            ("2.01.07.32", "RETENCIONES DEL 70%", "549"),
            ("2.01.07.33", "RETENCIONES DEL 1.00%", "549"),
            ("2.01.07.34", "RIMPE (1%)", "549"),
            ("2.01.07.35", "APLICABLES AL 10% COMISION", "549"),
            ("2.01.07.36", "APLICABLES AL 3%", "549"),
            ("2.01.07.37", "APLICABLES AL 10% NOTARIAS", "549"),
            ("2.01.07.45", "DEPOSITOS POR AVERIGUAR NV", "549"),
            ("2.01.07.46", "PATENTE MUNICIPAL POR PAGAR", None),
            ("2.01.08.", "CUENTAS POR PAGAR DIVERSAS/ RELACIONADAS", None),
            ("2.01.09.", "OTROS PASIVOS FINANCIEROS", None),
            ("2.01.10.", "ANTICIPOS DE CLIENTES", None),
            ("2.01.11.", "PASIVOS DIRECTAMENTE ASOCIADOS CON LOS ACTIVOS NO", None),
            ("2.01.12.", "PORCION CORRIENTE DE PROVISIONES POR BENEFICIOS A", None),
            ("2.01.12.01", "JUBILACION PATRONAL", None),
            ("2.01.12.02", "OTROS BENEFICIOS PARA LOS EMPLEADOS", None),
            ("2.01.12.03", "UTILIDADES POR PAGAR", None),
            ("2.01.13.", "OTROS PASIVOS CORRIENTES", None),
            ("2.02.", "PASIVO NO CORRIENTE", None),
            ("2.02.01.", "PASIVOS POR CONTRATOS DE ARRENDAMIENTO FINANCIERO", None),
            ("2.02.02.", "CUENTAS Y DOCUMENTOS POR PAGAR", None),
            ("2.02.02.01.", "LOCALES", None),
            ("2.02.02.01.01", "PRÉSTAMOS", None),
            ("2.02.02.01.02", "ANTICIPOS RECIBIDOS", None),
            ("2.02.02.01.03", "OTRAS", None),
            ("2.02.02.02.", "DEL EXTERIOR", None),
            ("2.02.03.", "OBLIGACIONES CON INSTITUCIONES FINANCIERAS", None),
            ("2.02.04.", "CUENTAS POR PAGAR DIVERSAS/RELACIONADAS", None),
            ("2.02.05.", "PORCIÓN NO CORRIENTE DE VALORES EMITIDOS", None),
            ("2.02.06.", "ANTICIPOS DE CLIENTES", None),
            ("2.02.07.", "PROVISIONES POR BENEFICIOS A EMPLEADOS", None),
            ("2.02.07.01", "JUBILACION PATRONAL", None),
            ("2.02.07.02", "OTROS BENEFICIOS NO CORRIENTES PARA LOS EMPLEADOS", None),
            ("2.02.08.", "OTRAS PROVISIONES", None),
            ("2.02.09.", "PASIVO DIFERIDO", None),
            ("2.02.10.", "OTROS PASIVOS NO CORRIENTES", None),
            ("3.", "PATRIMONIO NETO", None),
            ("3.01.", "CAPITAL", None),
            ("3.01.01", "CAPITAL SUSCRITO O  ASIGNADO", "601"),
            ("3.01.02", "(-) CAPITAL SUSCRITO NO PAGADO, ACCIONES EN TESORE", None),
            ("3.01.03", "FONDO PATRIMONIAL", None),
            ("3.01.04", "PATRIMONIO DE LOS NEGOCIOS FIDUCIARIOS", None),
            ("3.01.05", "PATRIMONIO DE LOS FONDOS DE INVERSIÓN", None),
            ("3.02.", "APORTES DE SOCIOS O ACCIONISTAS PARA FUTURA CAPITA", None),
            ("3.03.", "PRIMA POR EMISIÓN PRIMARIA DE ACCIONES", None),
            ("3.04.", "RESERVAS", None),
            ("3.04.01", "RESERVA LEGAL", "604"),
            ("3.04.02", "RESERVAS FACULTATIVA Y ESTATUTARIA", "605"),
            ("3.05.", "OTROS RESULTADOS INTEGRALES", None),
            ("3.06.", "RESULTADOS ACUMULADOS", None),
            ("3.06.01", "GANANCIAS ACUMULADAS", "611"),
            ("3.06.02", "(-) PÉRDIDAS ACUMULADAS", None),
            ("3.06.03", "RESULTADOS ACUMULADOS PROVENIENTES DE LA ADOPCION", None),
            ("3.06.04", "RESERVA DE CAPITAL", None),
            ("3.06.05", "RESERVA POR DONACIONES", None),
            ("3.06.06", "RESERVA POR VALUACIÓN", None),
            ("3.06.07", "SUPERÁVIT POR REVALUACIÓN DE INVERSIONES", None),
            ("3.07.", "RESULTADOS DEL EJERCICIO", None),
            ("3.07.01", "GANANCIA NETA DEL PERIODO", "615"),
            ("3.07.02", "(-) PÉRDIDA NETA DEL PERIODO", "616"),
            ("4.", "INGRESOS DE ACTIVIDADES ORDINARIAS", None),
            ("4.01.", "INGRESOS DE ACTIVIDADES ORDINARIAS", None),
            ("4.01.01.", "VENTA DE BIENES", None),
            ("4.01.01.01", "VENTA DE BIENES con iva", "6001"),
            ("4.01.01.02", "VENTAS DE BIENES  sin iva", "6003"),
            ("4.01.02.", "VENTA DE SERVICIO", None),
            ("4.01.02.01", "SERVICIO TECNICO", "6001"),
            ("4.01.02.02", "REFINANCIAMIENTO", "6001"),
            ("4.01.02.03", "MEDIACIONES", "6001"),
            ("4.01.02.04", "GARANTIAS", "6001"),
            ("4.01.02.05", "REFINANCIAMIENTO", "6001"),
            ("4.01.02.06", "MEDIACIONES", "6001"),
            ("4.01.02.07", "GARANTIAS", "6001"),
            ("4.01.02.08", "SERVICIO TECNICO", "6001"),
            ("4.01.03.", "CONTRATOS DE CONSTRUCCION", None),
            ("4.01.05.", "REGALÍAS", None),
            ("4.01.06.", "INTERESES", None),
            ("4.01.06.01", "INTERESES", "6115"),
            ("4.01.06.02", "INGRESOS ADMINISTRATIVOS", None),
            ("4.01.06.03", "INTERESES", None),
            ("4.01.06.04", "INGRESOS ADMINISTRATIVOS", None),
            ("4.01.07.", "DIVIDENDOS", None),
            ("4.01.08.", "GANANCIA POR MEDICION A VALOR RAZONABLE  DE ACTIVO", None),
            ("4.01.09.", "INGRESOS POR COMISIONES, PRESTACIÓN DE SERVICIOS,", None),
            ("4.01.10.", "INGRESOS  FINANCIEROS", None),
            ("4.01.10.01", "DIVIDENDOS", None),
            ("4.01.11.", "OTROS INGRESOS", None),
            ("4.01.11.01", "GANANCIA EN VENTA DE PROPIEDAD, PLANTA Y EQUIPO", None),
            ("4.01.11.02", "GANANCIA EN VENTA DE ACTIVOS BIOLOGICOS", None),
            ("4.01.11.03", "OTROS INGRESOS", "6093"),
            ("4.01.11.04", "SOBRANTE INVENTARIO", "6093"),
            ("4.01.11.05", "DESCUENTO EN COMPRAS", "6093"),
            ("4.01.12.", "(-) DESCUENTO EN VENTAS", None),
            ("4.01.12.01", "(-) DESCUENTO EN VENTAS", "6001"),
            ("4.01.13.", "(-) DEVOLUCIONES EN VENTAS", None),
            ("4.01.13.01", "(-) DEVOLUCIONES EN VENTAS", "6001"),
            ("4.01.14.", "(-) BONIFICACIÓN EN PRODUCTO", None),
            ("4.01.15.", "(-) OTRAS REBAJAS COMERCIALES", None),
            ("4.01.16.", "UTILIDAD EN CAMBIO", None),
            ("4.02.", "GANANCIA BRUTA", None),
            ("4.03.", "OTROS INGRESOS", None),
            ("5.", "COSTO DE VENTAS Y PRODUCCIÓN", None),
            ("5.01.", "COSTO DE VENTAS Y PRODUCCIÓN", None),
            ("5.01.01.", "MATERIALES UTILIZADOS O PRODUCTOS VENDIDOS", None),
            ("5.01.01.01", "(+) INVENTARIO INICIAL DE BIENES NO PRODUCIDOS POR", "7001"),
            ("5.01.01.02", "(+) COMPRAS NETAS LOCALES DE BIENES NO PRODUCIDOS", "7004"),
            ("5.01.01.03", "(+) IMPORTACIONES DE BIENES NO PRODUCIDOS POR LA C", None),
            ("5.01.01.04", "(-) INVENTARIO FINAL DE BIENES NO PRODUCIDOS POR L", "7010"),
            ("5.01.01.05", "(+) INVENTARIO INICIAL DE MATERIA PRIMA", None),
            ("5.01.01.06", "(+) COMPRAS NETAS LOCALES DE MATERIA PRIMA", None),
            ("5.01.01.07", "(+) IMPORTACIONES DE MATERIA PRIMA", None),
            ("5.01.01.08", "(-) INVENTARIO FINAL DE MATERIA PRIMA", None),
            ("5.01.01.09", "(+) INVENTARIO INICIAL DE PRODUCTOS EN PROCESO", None),
            ("5.01.01.10", "(-) INVENTARIO FINAL DE PRODUCTOS EN PROCESO", None),
            ("5.01.01.11", "(+) INVENTARIO INICIAL PRODUCTOS TERMINADOS", None),
            ("5.01.01.12", "(-) INVENTARIO FINAL DE PRODUCTOS TERMINADOS", None),
            ("5.01.01.13", "COSTO DE VENTAS", None),
            ("5.01.01.14", "COSTO DE VENTAS", None),
            ("5.01.02.", "(+) MANO DE OBRA DIRECTA", None),
            ("5.01.02.01", "SUELDOS Y BENEFICIOS SOCIALES", None),
            ("5.01.02.02", "GASTOS PLANES DE BENEFICIOS A EMPLEADOS", None),
            ("5.01.03.", "(+) MANO DE OBRA INDIRECTA", None),
            ("5.01.03.01", "SUELDOS Y BENEFICIOS SOCIALES", None),
            ("5.01.03.02", "GASTO PLANES DE BENEFICIOS A EMPLEADOS", None),
            ("5.01.04.", "(+) OTROS COSTOS INDIRECTOS DE FABRICACION", None),
            ("5.01.04.01", "DEPRECIACIÓN PROPIEDADES, PLANTA Y EQUIPO", None),
            ("5.01.04.02", "DETERIORO O PERDIDAS DE ACTIVOS BIOLOGICOS", None),
            ("5.01.04.03", "DETERIORO DE PROPIEDAD, PLANTA Y EQUIPO", None),
            ("5.01.04.04", "EFECTO VALOR NETO DE REALIZACION DE INVENTARIOS", None),
            ("5.01.04.05", "GASTO POR GARANTIAS EN VENTA DE PRODUCTOS O SERVIC", None),
            ("5.01.04.06", "MANTENIMIENTO Y REPARACIONES", None),
            ("5.01.04.07", "SUMINISTROS MATERIALES Y REPUESTOS", None),
            ("5.01.04.08", "OTROS COSTOS DE PRODUCCIÓN", None),
            ("5.01.05.", "COSTOS DE CONTRATOS DE CONSTRUCCIONES", None),
            ("5.01.05.01", "COSTOS DE ACUERDO A PORCENTAJES O GRADOS DE TERMIN", None),
            ("5.02.", "GASTOS", None),
            ("5.02.01.", "GASTOS DE VENTA", None),
            ("5.02.01.01", "SUELDOS, SALARIOS Y DEMÁS REMUNERACIONES", None),
            ("5.02.01.02", "APORTES A LA SEGURIDAD SOCIAL (INCLUIDO FONDO DE R", None),
            ("5.02.01.03", "BENEFICIOS SOCIALES E INDEMNIZACIONES", None),
            ("5.02.01.04", "GASTO PLANES DE BENEFICIOS A EMPLEADOS", None),
            ("5.02.01.05", "HONORARIOS, COMISIONES Y DIETAS A PERSONAS NATURAL", None),
            ("5.02.01.06", "REMUNERACIONES A OTROS TRABAJADORES AUTÓNOMOS", None),
            ("5.02.01.07", "HONORARIOS A EXTRANJEROS POR SERVICIOS OCASIONALES", None),
            ("5.02.01.08", "MANTENIMIENTO Y REPARACIONES", None),
            ("5.02.01.09", "ARRENDAMIENTO OPERATIVO", None),
            ("5.02.01.10", "COMISIONES", None),
            ("5.02.01.11", "PROMOCIÓN Y PUBLICIDAD", "7173"),
            ("5.02.01.12", "COMBUSTIBLES", None),
            ("5.02.01.13", "LUBRICANTES", None),
            ("5.02.01.14", "SEGUROS Y REASEGUROS (PRIMAS Y CESIONES)", None),
            ("5.02.01.15", "TRANSPORTE", None),
            ("5.02.01.16", "GASTOS DE GESTIÓN (AGASAJOS A ACCIONISTAS, TRABAJA", None),
            ("5.02.01.17", "GASTOS DE VIAJE", None),
            ("5.02.01.18", "AGUA, ENERGÍA, LUZ, Y TELECOMUNICACIONES", None),
            ("5.02.01.19", "NOTARIOS Y REGISTRADORES DE LA PROPIEDAD O MERCANT", None),
            ("5.02.01.20", "DESCUENTO GABY", None),
            ("5.02.01.20.", "DEPRECIACIONES:", None),
            ("5.02.01.20.01", "PROPIEDADES, PLANTA Y EQUIPO", None),
            ("5.02.01.20.02", "PROPIEDADES DE INVERSIÓN", None),
            ("5.02.01.21", "DESCUENTO ANDREA", None),
            ("5.02.01.21.", "AMORTIZACIONES", None),
            ("5.02.01.21.01", "INTANGIBLES", None),
            ("5.02.01.21.02", "OTROS ACTIVOS", None),
            ("5.02.01.22", "DESCUENTO YOEMIA", None),
            ("5.02.01.22.", "GASTO DETERIORO", None),
            ("5.02.01.22.01", "PROPIEDADES, PLANTA Y EQUIPO", None),
            ("5.02.01.22.02", "INVENTARIOS", None),
            ("5.02.01.22.03", "INSTRUMENTOS FINANCIEROS", None),
            ("5.02.01.22.04", "INTANGIBLES", None),
            ("5.02.01.22.05", "CUENTAS POR COBRAR", None),
            ("5.02.01.22.06", "OTROS ACTIVOS", None),
            ("5.02.01.23.", "GASTOS POR CANTIDADES ANORMALES DE UTILIZACION EN", None),
            ("5.02.01.24", "OBSEQUIO CLIENTES", None),
            ("5.02.02.", "GASTOS ADMINISTRATIVOS", None),
            ("5.02.02.01", "SUELDOS, SALARIOS Y DEMÁS REMUNERACIONES", None),
            ("5.02.02.02", "APORTES A LA SEGURIDAD SOCIAL (INCLUIDO FONDO DE R", None),
            ("5.02.02.03", "BENEFICIOS SOCIALES E INDEMNIZACIONES", None),
            ("5.02.02.04", "GASTO PLANES DE BENEFICIOS A EMPLEADOS", None),
            ("5.02.02.05", "HONORARIOS, COMISIONES Y DIETAS A PERSONAS NATURAL", None),
            ("5.02.02.06", "REMUNERACIONES A OTROS TRABAJADORES AUTÓNOMOS", None),
            ("5.02.02.07", "HONORARIOS A EXTRANJEROS POR SERVICIOS OCASIONALES", None),
            ("5.02.02.08", "MANTENIMIENTO Y REPARACIONES", None),
            ("5.02.02.09", "ARRENDAMIENTO OPERATIVO", None),
            ("5.02.02.10", "COMISIONES", None),
            ("5.02.02.11", "PROMOCIÓN Y PUBLICIDAD", None),
            ("5.02.02.12", "COMBUSTIBLES", None),
            ("5.02.02.13", "LUBRICANTES", None),
            ("5.02.02.14", "SEGUROS Y REASEGUROS (PRIMAS Y CESIONES)", None),
            ("5.02.02.15", "TRANSPORTE", None),
            ("5.02.02.16", "GASTOS DE GESTIÓN (AGASAJOS A ACCIONISTAS, TRABAJA", None),
            ("5.02.02.17", "GASTOS DE VIAJE", None),
            ("5.02.02.18", "AGUA, ENERGÍA, LUZ, Y TELECOMUNICACIONES", None),
            ("5.02.02.19", "NOTARIOS Y REGISTRADORES DE LA PROPIEDAD O MERCANT", None),
            ("5.02.02.20", "IMPUESTOS, CONTRIBUCIONES Y OTROS", None),
            ("5.02.02.21.", "DEPRECIACIONES", None),
            ("5.02.02.21.01", "PROPIEDADES, PLANTA Y EQUIPO", None),
            ("5.02.02.21.02", "PROPIEDADES DE INVERSIÓN", None),
            ("5.02.02.22.", "AMORTIZACIONES", None),
            ("5.02.02.22.01", "INTANGIBLES", None),
            ("5.02.02.22.02", "OTROS ACTIVOS", None),
            ("5.02.02.23.", "GASTO DETERIORO", None),
            ("5.02.02.23.01", "PROPIEDADES, PLANTA Y EQUIPO", None),
            ("5.02.02.23.02", "INVENTARIOS", None),
            ("5.02.02.23.03", "INSTRUMENTOS FINANCIEROS", None),
            ("5.02.02.23.04", "INTANGIBLES", None),
            ("5.02.02.23.05", "CUENTAS POR COBRAR", None),
            ("5.02.02.23.06", "OTROS ACTIVOS", None),
            ("5.02.02.24", "MANO DE OBRA", None),
            ("5.02.02.25", "ALIMENTACION", None),
            ("5.02.02.26", "ARRIENDOS", None),
            ("5.02.02.27", "ATENCIONES SOCIALES", None),
            ("5.02.02.28", "CAMARA DE COMERCIO", None),
            ("5.02.02.29", "CAMARA DEL LIBRO", None),
            ("5.02.02.30", "CORREO", None),
            ("5.02.02.31", "CURSOS Y SEMINARIOS", None),
            ("5.02.02.32", "DONACIONES", None),
            ("5.02.02.33", "ELABORACION IMANTADO", None),
            ("5.02.02.34", "ESTIBAJE", None),
            ("5.02.02.35", "FALLECIMIENTO", None),
            ("5.02.02.36", "FALTANTE INVENTARIO", None),
            ("5.02.02.37", "FIRMA ELECTRONICA", None),
            ("5.02.02.38", "FLETE", None),
            ("5.02.02.39", "GARANTIA/ESCUDOS", None),
            ("5.02.02.40", "GASTOS FINCA", None),
            ("5.02.02.41", "GASTOS LEGALES", None),
            ("5.02.02.42", "GASTOS LOGISTICA", None),
            ("5.02.02.43", "GASTOS NO DEDUCIBLES", None),
            ("5.02.02.44", "HOSPEDAJE", None),
            ("5.02.02.45", "INTERNET", None),
            ("5.02.02.46", "IVA QUE SE CARGA AL GASTO", None),
            ("5.02.02.47", "MANTENIMIENTO EQUIPO DE GARANTIAS", None),
            ("5.02.02.48", "MANTENIMIENTO EQUIPOS", None),
            ("5.02.02.49", "MANTENIMIENTO VEHICULO", None),
            ("5.02.02.50", "MATERIALES DE IMPRESION", None),
            ("5.02.02.51", "MATRICULA MOTOS", None),
            ("5.02.02.52", "MATRICULA VEHICULAR", None),
            ("5.02.02.53", "MEDIACION", None),
            ("5.02.02.54", "MULTAS", None),
            ("5.02.02.55", "PARQUEADERO", None),
            ("5.02.02.56", "PASAJES NACIONALES", None),
            ("5.02.02.57", "PATENTE MUNICIPAL", None),
            ("5.02.02.58", "PROVISION CUENTAS INCOBRABLES", None),
            ("5.02.02.59", "SALUD", None),
            ("5.02.02.60", "SEGURIDAD", None),
            ("5.02.02.61", "SEGURO CAMPESINO", None),
            ("5.02.02.62", "SERVICIOS ADMINISTRATIVOS", None),
            ("5.02.02.63", "SERVICIOS DE COBRANZA", None),
            ("5.02.02.64", "SERVICIOS DE CONFERENCIA", None),
            ("5.02.02.65", "SUMINISTROS DE ASEO", None),
            ("5.02.02.66", "SUMINISTROS DE COMPUTACION", None),
            ("5.02.02.67", "SUMINISTROS DE OFICINA", None),
            ("5.02.02.68", "SUMINISTROS Y MATERIALES", None),
            ("5.02.02.69", "TELEFONO", None),
            ("5.02.02.70", "UNIFORMES", None),
            ("5.02.02.71", "VARIOS", None),
            ("5.02.02.72", "VIVIENDA", None),
            ("5.02.02.73", "AJUSTE CENTAVOS", None),
            ("5.02.02.74", "VIVIENDA", None),
            ("5.02.02.75", "PEAJE", None),
            ("5.02.02.76", "FALLECIMIENTO", None),
            ("5.02.02.77", "AVALUO COMERCIAL", None),
            ("5.02.02.78", "ECOVALOR", None),
            ("5.02.03.", "GASTOS FINANCIEROS", None),
            ("5.02.03.01.", "GASTOS FINANCIEROS", None),
            ("5.02.03.01.01", "INTERESES PRESTAMOS", "7281"),
            ("5.02.03.01.02", "INTERESES SOBREGIRO", "7281"),
            ("5.02.03.01.03", "REFINANCIAMIENTO/INTERES", "7281"),
            ("5.02.03.01.04", "INTERES VEHICULAR", None),
            ("5.02.03.02.", "COMISIONES", None),
            ("5.02.03.02.01", "COMISIONES PAGADAS POR INTERMEDIACIÓN DE VALORES", None),
            ("5.02.03.02.02", "POR OPERACIONES BURSATILES", None),
            ("5.02.03.02.03", "POR OPERACIONES EXTRABURSATILES", None),
            ("5.02.03.02.04", "POR CONTRATOS DE UNDERWRITING", None),
            ("5.02.03.02.05", "POR COMISIÓN EN OPERACIONES", None),
            ("5.02.03.02.06", "POR INSCRIPCIONES", None),
            ("5.02.03.02.07", "POR MANTENIMIENTO DE INSCRIPCIÓN", None),
            ("5.02.03.02.08", "COMISION POR COBRO BANCO", "7269"),
            ("5.02.03.02.09", "COMISION TARJETA DE CREDITO", "7269"),
            ("5.02.03.03.", "COMISION TARJETA DE CREDITO", None),
            ("5.02.03.03.01", "PORTAFOLIO DE TERCEROS", None),
            ("5.02.03.03.02", "FONDOS ADMINISTRADOS", None),
            ("5.02.03.03.03", "FONDOS COLECTIVOS", None),
            ("5.02.03.03.04", "TITULARIZACIÓN", None),
            ("5.02.03.03.05", "FIDEICOMISOS MERCANTILES", None),
            ("5.02.03.03.06", "ENCARGOS FIDUCIARIOS", None),
            ("5.02.03.03.07", "POR CALIFICACION DE RIESGO", None),
            ("5.02.03.03.08", "POR REPRESENTACION DE OBLIGACIONISTAS", None),
            ("5.02.03.04", "INTERES VEHICULAR", None),
            ("5.02.03.04.", "CUSTODIA, REGISTRO, COMPENSACIÓN Y LIQUIDACIÓN", None),
            ("5.02.03.04.01", "CUSTODIA VALORES MATERIALIZADOS", None),
            ("5.02.03.04.02", "CUSTODIA VALORES DESMATERIALIZADOS", None),
            ("5.02.03.04.03", "COMPENSACIÓN Y LIQUIDACIÓN DE VALORES", None),
            ("5.02.03.04.04", "OTROS", None),
            ("5.02.03.05.", "GASTOS POR SERVICIOS DE ASESORIA Y ESTRUCTURACION", None),
            ("5.02.03.05.01", " POR ASESORÍA", None),
            ("5.02.03.05.02", "POR ESTRUCTURACIÓN DE OFERTA PÚBLICA DE VALORES", None),
            ("5.02.03.05.03", "POR ESTRUCTURACIÓN DE OFERTA PÚBLICA DE NEGOCIOS F", None),
            ("5.02.03.05.04", "OTROS", None),
            ("5.02.03.06", "GASTOS DE FINANCIAMIENTO DE ACTIVOS", None),
            ("5.02.03.07", "DIFERENCIA EN CAMBIO", None),
            ("5.02.03.08", "VALUACION DE INSTRUMENTOS FINANCIEROS A VALOR RAZO", None),
            ("5.02.03.09", "PERDIDA EN VENTA DE TITULOS VALORES", None),
            ("5.02.03.10", "PERDIDA EN VENTA DE PROPIEDAD, PLANTA Y EQUIPO", None),
            ("5.02.03.11", "PERDIDA EN VENTA DE ACTIVOS BIOLOGICOS", None),
            ("5.02.03.12", "OTROS GASTOS FINANCIEROS", None),
            ("5.02.04.", "OTROS GASTOS", None),
            ("5.02.04.01", "PERDIDA EN INVERSIONES EN ASOCIADAS / SUBSIDIARIAS", None),
            ("5.02.04.02", "OTROS", None),
        ]
        
        # Procesar datos y crear estructura con parent_code
        accounts_data = []
        for code, name, code_sri in accounts_raw:
            # Limpiar código (remover punto final si existe para almacenamiento)
            clean_code = code.rstrip('.')
            # El code_sri será el proporcionado o None si no tiene
            sri_code = code_sri if code_sri else None
            parent_code = get_parent_code(code)
            if parent_code:
                parent_code = parent_code.rstrip('.')
            
            account_type = determine_account_type(name, clean_code)
            accounts_data.append((clean_code, name, account_type, parent_code, sri_code))
        
        # Crear diccionario para mapear códigos a IDs de cuentas creadas
        accounts_map = {}
        
        # Crear cuentas en orden (primero las raíz, luego las hijas)
        # Ordenar por nivel de profundidad del código
        sorted_accounts = sorted(accounts_data, key=lambda x: (x[0].count('.'), x[0]))
        
        created_count = 0
        skipped_count = 0
        for code, name, account_type, parent_code, code_sri in sorted_accounts:
            # Verificar si la cuenta ya existe
            existing = await session.execute(
                select(Account).where(
                    Account.company_id == techcorp.id,
                    Account.code == code
                )
            )
            if existing.scalar_one_or_none():
                print(f"⏭️  Cuenta {code} ya existe, omitiendo...")
                skipped_count += 1
                continue
            
            # Obtener parent_id si existe
            parent_id = None
            if parent_code:
                parent_id = accounts_map.get(parent_code)
                if not parent_id:
                    print(f"⚠️  No se encontró cuenta padre {parent_code} para {code}")
                    skipped_count += 1
                    continue
            
            # Crear cuenta
            account = Account(
                company_id=techcorp.id,
                code=code,
                name=name,
                type=account_type,
                parent_id=parent_id,
                code_sri=code_sri,
                is_active=True
            )
            
            session.add(account)
            await session.flush()
            await session.refresh(account)
            
            accounts_map[code] = account.id
            created_count += 1
            print(f"✅ Creada cuenta: {code} - {name}")
        
        await session.commit()
        print(f"\n🎉 Plan de cuentas creado exitosamente!")
        print(f"📊 Total de cuentas creadas: {created_count}")
        if skipped_count > 0:
            print(f"⏭️  Cuentas omitidas (ya existían o sin padre): {skipped_count}")


if __name__ == "__main__":
    asyncio.run(seed_chart_of_accounts())
