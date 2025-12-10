from typing import List, Optional, Dict, Tuple, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date
import unicodedata
import re

from app.core.exceptions import NotFoundException
from app.models.bank import Bank, ClientBankAccount, ClientBankAccountStatus, BankInterbank
from app.models.invoice import Invoice, InvoiceStatus, InvoiceItem
from app.models.client import Client
from app.models.receivables import AccountReceivable
from app.models.category import Category
from app.models.sales_note import SalesNote
from app.models.treasury import BankAccount
from app.models.company import Company
from app.services.bank_file_processor_service import normalizar_nombre_cliente


class CollectionService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    @staticmethod
    def _normalizar_nombre_cliente(nombre: str) -> str:
        """Normaliza el nombre del cliente: mayúsculas, sin tildes, sin caracteres especiales excepto ñ."""
        if not nombre:
            return ""
        
        # Convertir a mayúsculas
        nombre = nombre.upper()
        
        # Normalizar unicode (NFD separa caracteres base de diacríticos)
        nombre = unicodedata.normalize('NFD', nombre)
        
        # Eliminar tildes y diacríticos, pero mantener la ñ
        resultado = []
        for char in nombre:
            # Si es una ñ (mayúscula o minúscula), mantenerla
            if char in ['Ñ', 'ñ']:
                resultado.append('Ñ')
            # Si es un carácter base (sin diacrítico), mantenerlo
            elif unicodedata.category(char) != 'Mn':  # Mn = Mark, nonspacing (diacríticos)
                resultado.append(char)
        
        nombre = ''.join(resultado)
        
        # Eliminar caracteres especiales, mantener solo letras, números, espacios y ñ
        nombre = re.sub(r'[^A-Z0-9\sÑ]', '', nombre)
        
        # Limpiar espacios múltiples
        nombre = ' '.join(nombre.split())
        
        return nombre

    async def get_collections(
        self,
        bank_id: str,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Genera las líneas de cobro según el banco especificado y calcula categorías"""
        
        # Obtener el banco
        bank_result = await self.db.execute(
            select(Bank).where(Bank.id == bank_id)
        )
        bank = bank_result.scalar_one_or_none()
        
        if not bank:
            raise NotFoundException("Bank not found")
        
        bank_name_lower = bank.name.lower()
        
        # Determinar qué método usar según el nombre del banco
        collection_lines = []
        if "pacifico" in bank_name_lower or "pacífico" in bank_name_lower:
            collection_lines = await self._get_pacifico_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id,
                category_id=category_id
            )
        elif "banecuador" in bank_name_lower:
            collection_lines = await self._get_banecuador_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id,
                category_id=category_id
            )
        elif "guayaquil" in bank_name_lower:
            collection_lines = await self._get_guayaquil_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id,
                category_id=category_id
            )
        elif "pichincha" in bank_name_lower:
            collection_lines = await self._get_pichincha_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id,
                category_id=category_id
            )
        elif "internacional" in bank_name_lower:
            collection_lines = await self._get_internacional_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id,
                category_id=category_id
            )
        
        # Calcular categorías con totales (solo del banco seleccionado)
        categories = await self._calculate_categories_totals(
            bank_id=bank_id,
            bank=bank,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            company_id=company_id,
            category_id=category_id
        )
        
        return {
            "lines": collection_lines,
            "categories": categories
        }

    async def _get_pacifico_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[str]:
        """Genera las líneas de cobro para Banco Pacífico según la plantilla especificada"""
        
        # Verificar el type_gestion del banco
        type_gestion = bank.type_gestion or ""
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        interbank_relations_map = {}  # Mapa de bank_interbank_id -> BankInterbank para obtener bce_code
        
        if type_gestion.lower() == "propio":
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            interbank_relations = await self.db.execute(
                select(BankInterbank).options(
                    selectinload(BankInterbank.bank)
                ).where(
                    and_(
                        BankInterbank.bank_id == bank_id,
                        BankInterbank.is_active == True
                    )
                )
            )
            relations = interbank_relations.scalars().all()
            
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
                interbank_relations_map[relation.id] = relation
        else:
            valid_bank_ids = [bank_id]
        
        # Obtener facturas autorizadas en el rango de fechas
        invoice_query = select(Invoice).options(
            selectinload(Invoice.client),
            selectinload(Invoice.items)
        ).join(
            Client, Invoice.client_id == Client.id
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            invoice_query = invoice_query.where(Client.category_id == category_id)
        
        invoice_result = await self.db.execute(invoice_query)
        invoices = invoice_result.scalars().all()
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Crear diccionario de cuotas por invoice_id
        receivables_by_invoice = {}
        for rec in receivables:
            if rec.invoice_id:
                if rec.invoice_id not in receivables_by_invoice:
                    receivables_by_invoice[rec.invoice_id] = []
                receivables_by_invoice[rec.invoice_id].append(rec)
        
        collection_lines = []
        
        # Procesar cada factura
        for invoice in invoices:
            # Obtener cliente
            client = invoice.client
            
            if not client:
                continue
            
            # Obtener cuentas bancarias del cliente según type_gestion
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ])
            ]
            
            # Construir condiciones de búsqueda según type_gestion
            if type_gestion.lower() == "propio":
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            elif type_gestion.lower() == "interbancario":
                if valid_bank_interbank_ids:
                    account_conditions.append(
                        or_(
                            ClientBankAccount.bank_id.in_(valid_bank_ids),
                            ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)
                        )
                    )
                else:
                    account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            else:
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code) y nombre del banco
                    bank_code = ""
                    bank_name = ""
                    
                    # Si tiene cuenta interbancaria, usar el nombre del banco interbancario
                    if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                        relation = interbank_relations_map[account.bank_interbank_id]
                        if relation and relation.bce_code:
                            bank_code = str(relation.bce_code).strip()
                        if relation and relation.name:
                            bank_name = str(relation.name).strip()
                    elif account.bank_interbank:
                        bce_code = getattr(account.bank_interbank, 'bce_code', None)
                        if bce_code:
                            bank_code = str(bce_code).strip()
                        if account.bank_interbank.name:
                            bank_name = str(account.bank_interbank.name).strip()
                    
                    # Si no tiene interbancario, usar el banco directo
                    if not bank_name and account.bank and account.bank.name:
                        bank_name = str(account.bank.name).strip()
                    
                    # Obtener código del banco si no se obtuvo antes
                    if not bank_code:
                        if type_gestion.lower() == "interbancario":
                            if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                                relation = interbank_relations_map[account.bank_interbank_id]
                                if relation and relation.bce_code:
                                    bank_code = str(relation.bce_code).strip()
                            elif account.bank_interbank:
                                bce_code = getattr(account.bank_interbank, 'bce_code', None)
                                if bce_code:
                                    bank_code = str(bce_code).strip()
                        elif account.bank_interbank:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                    
                    # Mapear tipo de cuenta
                    account_type = "00"  # Por defecto Cuenta Corriente
                    if account.account_type:
                        account_type_lower = str(account.account_type).lower().strip()
                        if "ahorro" in account_type_lower or "savings" in account_type_lower:
                            account_type = "10"
                        elif "corriente" in account_type_lower or "checking" in account_type_lower:
                            account_type = "00"
                    
                    # Calcular valores de IVA y bases imponibles
                    receivables = receivables_by_invoice.get(invoice.id, [])
                    
                    # Cargar items de la factura si no están cargados
                    if not invoice.items:
                        items_result = await self.db.execute(
                            select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id)
                        )
                        items = items_result.scalars().all()
                    else:
                        items = invoice.items
                    
                    # Determinar si es interbancario o no según type_gestion
                    is_interbancario = type_gestion.lower() == "interbancario"
                    
                    if is_interbancario:
                        # Formato interbancario (1OCPCI...)
                        line = self._generate_pacifico_collection_line(
                            invoice=invoice,
                            client=client,
                            account_number=account_number,
                            account_type=account_type,
                            bank_code=bank_code,
                            bank_name=bank_name,
                            receivables=receivables,
                            items=items
                        )
                    else:
                        # Formato Pacífico normal (CU...)
                        line = self._generate_pacifico_simple_collection_line(
                            invoice=invoice,
                            client=client,
                            account_number=account_number,
                            account_type=account_type,
                            receivables=receivables
                    )
                    if line:
                        collection_lines.append(line)
        
        return collection_lines

    def _generate_pacifico_collection_line(
        self,
        invoice: Invoice,
        client: Client,
        account_number: str,
        account_type: str,
        bank_code: str,
        bank_name: str,
        receivables: List[AccountReceivable],
        items: List[InvoiceItem]
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco Pacífico según la plantilla especificada"""
        
        # Calcular el valor total
        # Si hay cuotas, usar el balance de las cuotas, sino usar el total de la factura
        total_amount = Decimal("0")
        if receivables:
            for rec in receivables:
                total_amount += rec.balance or Decimal("0")
        else:
            total_amount = invoice.total_amount or Decimal("0")
        
        # Si el monto es 0 o negativo, no generar línea
        if total_amount <= 0:
            return None
        
        # Calcular IVA y bases imponibles de servicios y bienes
        iva_services = Decimal("0")
        iva_goods = Decimal("0")
        base_services = Decimal("0")
        base_goods = Decimal("0")
        
        for item in items:
            # Determinar si es servicio o bien (producto)
            is_service = item.service_id is not None
            is_good = item.product_id is not None
            
            if is_service:
                # Es un servicio
                base_services += item.subtotal or Decimal("0")
                iva_services += item.iva_amount or Decimal("0")
            elif is_good:
                # Es un bien (producto)
                base_goods += item.subtotal or Decimal("0")
                iva_goods += item.iva_amount or Decimal("0")
        
        # 1-1: Tipo Archivo (Siempre "1")
        tipo_archivo = "1"
        
        # 2-4: Transacción (Siempre "OCP")
        transaccion = "OCP"
        
        # 5-6: Código de Servicio (Siempre "CI")
        codigo_servicio = "CI"
        
        # 7-8: Tipo de Cuenta ("00" o "10")
        tipo_cuenta = account_type
        
        # 9-16: No utilizado (Siempre ceros)
        no_utilizado_1 = "00000000"
        
        # 17-31: Valor (13 enteros + 2 decimales sin separador)
        valor = self._format_amount_13_2(total_amount)
        
        # 32-46: Identificación del Servicio (invoice_number sin guiones, 15 caracteres)
        invoice_number_clean = re.sub(r'[^\d]', '', invoice.invoice_number) if invoice.invoice_number else ""
        identificacion_servicio = invoice_number_clean[:15].ljust(15)
        
        # 47-66: Referencia para el estado de cuenta (20 caracteres)
        # Usar el nombre del banco normalizado (mayúsculas, sin tildes, máximo 20 caracteres)
        if bank_name:
            referencia = normalizar_nombre_cliente(bank_name)[:20].ljust(20)
        else:
            referencia = " " * 20
        
        # 67-68: Forma de pago (Siempre "CU")
        forma_pago = "CU"
        
        # 69-71: Moneda (Siempre "USD")
        moneda = "USD"
        
        # 72-101: Nombre del Tercero (30 caracteres) - normalizado a mayúsculas, sin tildes, respetando ñ
        nombre_tercero = ""
        if client.business_name:
            nombre_tercero = client.business_name
        else:
            nombre_tercero = client.full_name or ""
        # Normalizar el nombre (mayúsculas, sin tildes, sin guiones, respetando ñ)
        nombre_tercero = normalizar_nombre_cliente(nombre_tercero)
        nombre_tercero = nombre_tercero[:30].ljust(30)
        
        # 102-103: No utilizado (Espacios en blanco)
        no_utilizado_2 = "  "
        
        # 104-105: No utilizado (Espacios en blanco)
        no_utilizado_3 = "  "
        
        # 106-106: Tipo NUC del Tercero (C: Cédula, R: RUC, P: Pasaporte)
        tipo_nuc = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            # Para persona natural, verificar si es cédula o pasaporte
            # Asumimos que si tiene 10 dígitos es cédula, si tiene más es pasaporte
            identification = client.identification or ""
            if len(identification) == 10:
                tipo_nuc = "C"
            else:
                tipo_nuc = "P"
        
        # 107-120: Número único del Tercero (14 caracteres)
        numero_nuc = (client.identification[:14] if client.identification else "").ljust(14)
        
        # 121-181: No Utilizado (61 espacios en blanco)
        no_utilizado_4 = " " * 61
        
        # 182-183: Código de Banco (2 caracteres)
        # Tomar los primeros 2 caracteres del bce_code
        codigo_banco = (bank_code[:2] if bank_code else "").ljust(2)
        
        # 184-203: Número de Cuenta (20 caracteres)
        numero_cuenta = (account_number[:20] if account_number else "").ljust(20)
        
        # 204-212: Valor IVA Servicios (7 enteros + 2 decimales sin separador)
        # valor_iva_servicios = self._format_amount_7_2(iva_services)
        
        # 213-213: Tipo Prestación (Siempre "A")
        tipo_prestacion = "000000000A000000000"
        
        # 214-222: Valor IVA Bienes (7 enteros + 2 decimales sin separador)
        # valor_iva_bienes = self._format_amount_7_2(iva_goods)
        
        # # 223-232: Valor Base Imponible Servicios (8 enteros + 2 decimales sin separador)
        # valor_base_servicios = self._format_amount_8_2(base_services)
        
        # # 233-242: Valor Base Imponible Bienes (8 enteros + 2 decimales sin separador)
        # valor_base_bienes = self._format_amount_8_2(base_goods)
        
        # Construir la línea completa (242 caracteres)
        line = (
            tipo_archivo +
            transaccion +
            codigo_servicio +
            tipo_cuenta +
            no_utilizado_1 +
            valor +
            identificacion_servicio +
            referencia +
            forma_pago +
            moneda +
            nombre_tercero +
            no_utilizado_2 +
            no_utilizado_3 +
            tipo_nuc +
            numero_nuc +
            no_utilizado_4 +
            codigo_banco +
            numero_cuenta +
            # valor_iva_servicios +
            tipo_prestacion
            # valor_iva_bienes +
            # valor_base_servicios +
            # valor_base_bienes
        )
        
        return line

    def _generate_pacifico_simple_collection_line(
        self,
        invoice: Invoice,
        client: Client,
        account_number: str,
        account_type: str,
        receivables: List[AccountReceivable]
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco Pacífico (formato simple, no interbancario)
        Formato: CU	(vacío)	VALOR	CODIGO_CUENTA	(vacío)	(vacío)	CUENTA	(vacío)	VALOR	FAC/NV	(vacío)	TIPO_ID	CEDULA	(vacío)	NOMBRE
        Ejemplo: CU		30	10				1056913222	16.25	001000018004146	C	1500547748	CALAPUCHA TAPUY RITA MARIBEL
        """
        
        # Calcular el valor total
        # Si hay cuotas, usar el balance de las cuotas, sino usar el total de la factura
        total_amount = Decimal("0")
        if receivables:
            for rec in receivables:
                total_amount += rec.balance or Decimal("0")
        else:
            total_amount = invoice.total_amount or Decimal("0")
        
        # Si el monto es 0 o negativo, no generar línea
        if total_amount <= 0:
            return None
        
        # CU: Débito cuenta (siempre "CU")
        cu = "CU"
        
        # (vacío)
        vacio_1 = ""
        
        # VALOR: valor total como entero (sin decimales)
        valor_entero = str(int(total_amount))
        
        # CODIGO_CUENTA: código de tipo de cuenta (10 para ahorro, 00 para corriente)
        codigo_cuenta = account_type
        
        # (vacío)
        vacio_2 = ""
        
        # (vacío)
        vacio_3 = ""
        
        # CUENTA: número de cuenta bancaria
        cuenta = account_number.strip() if account_number else ""
        
        # (vacío)
        vacio_4 = ""
        
        # VALOR: valor total con decimales (formato 16.25)
        valor_decimal = f"{total_amount:.2f}"
        
        # FAC/NV: número de factura sin guiones
        invoice_number_clean = re.sub(r'[^\d]', '', invoice.invoice_number) if invoice.invoice_number else ""
        fac_nv = invoice_number_clean
        
        # (vacío)
        vacio_5 = ""
        
        # TIPO_ID: tipo de identificación (C: Cédula, R: RUC, P: Pasaporte)
        tipo_id = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            identification = client.identification or ""
            if len(identification) == 10:
                tipo_id = "C"
            elif len(identification) > 10:
                tipo_id = "P"
        
        # CEDULA: identificación del cliente
        cedula = client.identification.strip() if client.identification else ""
        
        # (vacío)
        vacio_6 = ""
        
        # NOMBRE: nombre del cliente normalizado (mayúsculas, sin tildes, respetando ñ)
        nombre_cliente = ""
        if client.business_name:
            nombre_cliente = client.business_name
        else:
            nombre_cliente = client.full_name or ""
        nombre_cliente = normalizar_nombre_cliente(nombre_cliente)
        
        # Construir la línea separada por tabs
        line = "\t".join([
            cu,
            vacio_1,
            valor_entero,
            codigo_cuenta,
            vacio_2,
            vacio_3,
            cuenta,
            vacio_4,
            valor_decimal,
            fac_nv,
            vacio_5,
            tipo_id,
            cedula,
            vacio_6,
            nombre_cliente
        ])
        
        return line

    async def _get_banecuador_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[str]:
        """Genera las líneas de cobro para Banco del Ecuador
        Formato: VALOR|CUENTA BAN|COD BAND|RELLENO|N FAC UTIMOS 9 DIGITOS|NOMBRE CLIENTE|CEDULA|FAC O NV Y NUMERACION/NUMERO DE CUOTAS
        Ejemplo: 15.00|0130355995|04|00|000001738|ESCALANTE PROAÑO VICTOR FABIAN|1802724268|FAC 001-002-000001738 3-3
        """
        
        # Verificar el type_gestion del banco
        type_gestion = bank.type_gestion or ""
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        interbank_relations_map = {}  # Mapa de bank_interbank_id -> BankInterbank para obtener bce_code
        
        if type_gestion.lower() == "propio":
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            interbank_relations = await self.db.execute(
                select(BankInterbank).options(
                    selectinload(BankInterbank.bank)
                ).where(
                    and_(
                        BankInterbank.bank_id == bank_id,
                        BankInterbank.is_active == True
                    )
                )
            )
            relations = interbank_relations.scalars().all()
            
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
                interbank_relations_map[relation.id] = relation
        else:
            valid_bank_ids = [bank_id]
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        # Incluir tanto facturas como notas de venta
        receivables_query = select(AccountReceivable).options(
            selectinload(AccountReceivable.client),
            selectinload(AccountReceivable.invoice),
            selectinload(AccountReceivable.sales_note)
        ).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta,
                AccountReceivable.balance > 0  # Solo cuotas con saldo pendiente
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Agrupar receivables por invoice_id o sales_note_id para contar cuotas
        receivables_by_document = {}
        for rec in receivables:
            if rec.invoice_id:
                key = f"invoice_{rec.invoice_id}"
            elif rec.sales_note_id:
                key = f"sales_note_{rec.sales_note_id}"
            else:
                continue
            
            if key not in receivables_by_document:
                receivables_by_document[key] = []
            receivables_by_document[key].append(rec)
        
        collection_lines = []
        
        # Procesar cada cuota
        for receivable in receivables:
            # Obtener cliente
            client = receivable.client
            if not client:
                continue
            
            # Determinar si es factura o nota de venta
            invoice = receivable.invoice
            sales_note = receivable.sales_note
            document_number = None
            document_type = None
            total_cuotas = 0
            
            if invoice:
                document_number = invoice.invoice_number
                document_type = "FAC"
                # Contar cuotas de esta factura
                key = f"invoice_{invoice.id}"
                if key in receivables_by_document:
                    total_cuotas = len(receivables_by_document[key])
            elif sales_note:
                document_number = sales_note.sales_note_number
                document_type = "NV"
                # Contar cuotas de esta nota de venta
                key = f"sales_note_{sales_note.id}"
                if key in receivables_by_document:
                    total_cuotas = len(receivables_by_document[key])
            else:
                continue
            
            if not document_number:
                continue
            
            # Obtener cuentas bancarias del cliente según type_gestion
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ])
            ]
            
            # Construir condiciones de búsqueda según type_gestion
            if type_gestion.lower() == "propio":
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            elif type_gestion.lower() == "interbancario":
                if valid_bank_interbank_ids:
                    account_conditions.append(
                        or_(
                            ClientBankAccount.bank_id.in_(valid_bank_ids),
                            ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)
                        )
                    )
                else:
                    account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            else:
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code)
                    bank_code = ""
                    if type_gestion.lower() == "interbancario":
                        if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                            relation = interbank_relations_map[account.bank_interbank_id]
                            if relation and relation.bce_code:
                                bank_code = str(relation.bce_code).strip()
                        elif account.bank_interbank:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                    elif account.bank_interbank:
                        bce_code = getattr(account.bank_interbank, 'bce_code', None)
                        if bce_code:
                            bank_code = str(bce_code).strip()
                    
                    # Si no hay código de banco, usar el ID del banco o un valor por defecto
                    if not bank_code:
                        # Intentar obtener de la relación directa del banco
                        if account.bank and hasattr(account.bank, 'bce_code'):
                            bank_code = str(account.bank.bce_code).strip() if account.bank.bce_code else "04"
                        else:
                            bank_code = "04"  # Valor por defecto
                    
                    # Generar línea de cobro
                    line = self._generate_banecuador_collection_line(
                        receivable=receivable,
                        client=client,
                        account_number=account_number,
                        bank_code=bank_code,
                        document_number=document_number,
                        document_type=document_type,
                        total_cuotas=total_cuotas
                    )
                    if line:
                        collection_lines.append(line)
        
        return collection_lines
    
    def _generate_banecuador_collection_line(
        self,
        receivable: AccountReceivable,
        client: Client,
        account_number: str,
        bank_code: str,
        document_number: str,
        document_type: str,
        total_cuotas: int
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco del Ecuador
        Formato: VALOR|CUENTA BAN|COD BAND|RELLENO|N FAC UTIMOS 9 DIGITOS|NOMBRE CLIENTE|CEDULA|FAC O NV Y NUMERACION/NUMERO DE CUOTAS
        """
        
        # VALOR: monto de la cuota (balance)
        valor = float(receivable.balance or 0)
        if valor <= 0:
            return None
        
        # Formatear valor con 2 decimales
        valor_str = f"{valor:.2f}"
        
        # CUENTA BAN: número de cuenta bancaria
        cuenta_ban = account_number.strip() if account_number else ""
        
        # COD BAND: código del banco (bce_code), tomar últimos 2 dígitos si es necesario
        cod_band = bank_code.strip() if bank_code else "04"
        # Si el código tiene más de 2 dígitos, tomar los últimos 2
        if len(cod_band) > 2:
            cod_band = cod_band[-2:]
        # Si tiene menos de 2 dígitos, rellenar con ceros a la izquierda
        cod_band = cod_band.zfill(2)
        
        # RELLENO: siempre "00"
        relleno = "00"
        
        # N FAC UTIMOS 9 DIGITOS: últimos 9 dígitos del número de factura/nota de venta
        # Extraer solo dígitos del número de documento
        digits_only = ''.join(filter(str.isdigit, document_number))
        if len(digits_only) >= 9:
            n_fac_ultimos_9 = digits_only[-9:]
        else:
            n_fac_ultimos_9 = digits_only.zfill(9)
        
        # NOMBRE CLIENTE: nombre completo del cliente (mayúsculas, sin tildes, sin caracteres especiales excepto ñ)
        nombre_cliente = ""
        if client.business_name:
            nombre_cliente = client.business_name.strip()
        else:
            nombre_cliente = client.full_name.strip()
        # Remover espacios múltiples
        nombre_cliente = " ".join(nombre_cliente.split())
        # Normalizar: mayúsculas, sin tildes, sin caracteres especiales excepto ñ
        nombre_cliente = self._normalizar_nombre_cliente(nombre_cliente)
        
        # CEDULA: identificación del cliente
        cedula = client.identification.strip() if client.identification else ""
        
        # FAC O NV Y NUMERACION/NUMERO DE CUOTAS: "FAC" o "NV" + número completo + número de cuotas
        # Formato: "FAC 001-002-000001738 3-3" donde el último "3-3" es total_cuotas-total_cuotas
        numeracion_cuotas = f"{document_type} {document_number} {total_cuotas}-{total_cuotas}"
        
        # Construir la línea completa separada por |
        line = f"{valor_str}|{cuenta_ban}|{cod_band}|{relleno}|{n_fac_ultimos_9}|{nombre_cliente}|{cedula}|{numeracion_cuotas}"
        
        return line

    async def _get_internacional_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[str]:
        """Genera las líneas de cobro para Banco Internacional
        Formato separado por tabs: CO	CTA EMPRESA	SECUENCIAL	SECUENCIAL DE FC/NV	CEDULA		USD	VALOR	CTA	COD. BANC	AHORRO O CORRIENTE	CUENTA		CEDULA (C) RUC (R) PASAPORTE(P)		CED, RUC, PAS	NOMBRE	DIRECCION	TELF	CIUDAD	NUM FAC / NV	NUM FAC / NV	VALOR	NA	NA	NA	0	NA	NA
        """
        
        # Obtener la empresa para obtener la cuenta bancaria
        company_result = await self.db.execute(
            select(Company).where(Company.id == company_id)
        )
        company = company_result.scalar_one_or_none()
        if not company:
            raise NotFoundException("Company not found")
        
        # Obtener la cuenta bancaria de la empresa para este banco
        # Buscar por bank_name que coincida con el nombre del banco
        bank_account_result = await self.db.execute(
            select(BankAccount).where(
                and_(
                    BankAccount.company_id == company_id,
                    BankAccount.bank_name.ilike(f"%{bank.name}%")
                )
            ).limit(1)
        )
        company_bank_account = bank_account_result.scalar_one_or_none()
        company_account_number = company_bank_account.account_number if company_bank_account else ""
        
        # Verificar el type_gestion del banco
        type_gestion = bank.type_gestion or ""
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        interbank_relations_map = {}
        
        if type_gestion.lower() == "propio":
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            interbank_relations = await self.db.execute(
                select(BankInterbank).options(
                    selectinload(BankInterbank.bank)
                ).where(
                    and_(
                        BankInterbank.bank_id == bank_id,
                        BankInterbank.is_active == True
                    )
                )
            )
            relations = interbank_relations.scalars().all()
            
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
                interbank_relations_map[relation.id] = relation
        else:
            valid_bank_ids = [bank_id]
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).options(
            selectinload(AccountReceivable.client),
            selectinload(AccountReceivable.invoice),
            selectinload(AccountReceivable.sales_note)
        ).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta,
                AccountReceivable.balance > 0
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Agrupar receivables por invoice_id o sales_note_id para contar cuotas y obtener secuencial
        receivables_by_document = {}
        for rec in receivables:
            if rec.invoice_id:
                key = f"invoice_{rec.invoice_id}"
            elif rec.sales_note_id:
                key = f"sales_note_{rec.sales_note_id}"
            else:
                continue
            
            if key not in receivables_by_document:
                receivables_by_document[key] = []
            receivables_by_document[key].append(rec)
        
        collection_lines = []
        secuencial = 1  # Contador secuencial para cada línea
        
        # Procesar cada cuota
        for receivable in receivables:
            # Obtener cliente
            client = receivable.client
            if not client:
                continue
            
            # Determinar si es factura o nota de venta
            invoice = receivable.invoice
            sales_note = receivable.sales_note
            document_number = None
            document_type = None
            
            if invoice:
                document_number = invoice.invoice_number
                document_type = "FAC"
            elif sales_note:
                document_number = sales_note.sales_note_number
                document_type = "NV"
            else:
                continue
            
            if not document_number:
                continue
            
            # Obtener cuentas bancarias del cliente según type_gestion
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ])
            ]
            
            # Construir condiciones de búsqueda según type_gestion
            if type_gestion.lower() == "propio":
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            elif type_gestion.lower() == "interbancario":
                if valid_bank_interbank_ids:
                    account_conditions.append(
                        or_(
                            ClientBankAccount.bank_id.in_(valid_bank_ids),
                            ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)
                        )
                    )
                else:
                    account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            else:
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code)
                    bank_code = ""
                    if type_gestion.lower() == "interbancario":
                        if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                            relation = interbank_relations_map[account.bank_interbank_id]
                            if relation and relation.bce_code:
                                bank_code = str(relation.bce_code).strip()
                        elif account.bank_interbank:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                    elif account.bank_interbank:
                        bce_code = getattr(account.bank_interbank, 'bce_code', None)
                        if bce_code:
                            bank_code = str(bce_code).strip()
                    
                    # Si no hay código de banco, usar un valor por defecto
                    if not bank_code:
                        bank_code = "32"  # Valor por defecto para Internacional
                    
                    # Generar línea de cobro
                    line = self._generate_internacional_collection_line(
                        receivable=receivable,
                        client=client,
                        account_number=account_number,
                        bank_code=bank_code,
                        document_number=document_number,
                        company_account_number=company_account_number,
                        secuencial=secuencial,
                        account=account
                    )
                    if line:
                        collection_lines.append(line)
                        secuencial += 1
        
        return collection_lines
    
    def _generate_internacional_collection_line(
        self,
        receivable: AccountReceivable,
        client: Client,
        account_number: str,
        bank_code: str,
        document_number: str,
        company_account_number: str,
        secuencial: int,
        account: ClientBankAccount
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco Internacional
        Formato separado por tabs (\t)
        """
        
        # VALOR: monto de la cuota (balance)
        valor = float(receivable.balance or 0)
        if valor <= 0:
            return None
        
        # Formatear valor sin decimales (en centavos)
        valor_centavos = int(round(valor * 100))
        
        # CO: siempre "CO"
        co = "CO"
        
        # CTA EMPRESA: valor fijo "800638421" (no usar company_account_number)
        cta_empresa = "800638421"
        
        # SECUENCIAL: número secuencial
        secuencial_str = str(secuencial)
        
        # SECUENCIAL DE FC/NV: últimos dígitos del número de documento (ej: 149871 de 001-000-018004121)
        # Extraer solo dígitos y tomar los últimos 6 dígitos
        digits_only = ''.join(filter(str.isdigit, document_number))
        if len(digits_only) >= 6:
            secuencial_fc_nv = digits_only[-6:]
        else:
            secuencial_fc_nv = digits_only.zfill(6) if digits_only else "000000"
        
        # CEDULA: identificación del cliente
        cedula = client.identification.strip() if client.identification else ""
        
        # USD: moneda (siempre USD)
        moneda = "USD"
        
        # VALOR: valor en centavos
        valor_str = str(valor_centavos)
        
        # CTA: siempre "CTA"
        cta = "CTA"
        
        # COD. BANC: código del banco
        cod_banc = bank_code.strip() if bank_code else "32"
        
        # AHO o CTE: tipo de cuenta (AHO para ahorro, CTE para corriente)
        tipo_cuenta = "AHO"  # Por defecto ahorro
        if account.account_type:
            account_type_lower = str(account.account_type).lower().strip()
            if "corriente" in account_type_lower or "checking" in account_type_lower:
                tipo_cuenta = "CTE"
            elif "ahorro" in account_type_lower or "savings" in account_type_lower:
                tipo_cuenta = "AHO"
        
        # CUENTA: número de cuenta bancaria del cliente
        cuenta = account_number.strip() if account_number else ""
        
        # C, R, P: tipo de identificación
        tipo_id = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            identification = client.identification or ""
            if len(identification) == 10:
                tipo_id = "C"
            elif len(identification) > 10:
                tipo_id = "P"
        
        # CED, RUC, PAS: identificación del cliente
        identificacion = client.identification.strip() if client.identification else ""
        
        # NOMBRE: nombre completo del cliente (usar full_name, no business_name)
        nombre_cliente = client.full_name.strip() if client.full_name else ""
        # Normalizar nombre: mayúsculas, sin tildes, sin comas, sin puntos
        nombre_cliente = normalizar_nombre_cliente(nombre_cliente)
        
        # DIRECCION: dirección del cliente (puede estar en addresses JSON o en address legacy)
        # Dividir en dos campos según el ejemplo
        direccion_completa = ""
        if client.addresses and isinstance(client.addresses, list) and len(client.addresses) > 0:
            primary_index = client.primary_address_index if client.primary_address_index is not None else 0
            if primary_index < len(client.addresses):
                direccion_completa = str(client.addresses[primary_index]).strip()
        elif client.address:
            direccion_completa = client.address.strip()
        
        # Normalizar dirección: mayúsculas, sin tildes, sin comas, sin puntos
        direccion_completa = normalizar_nombre_cliente(direccion_completa)
        
        # Dividir la dirección en dos partes (aproximadamente por la mitad o en un punto lógico)
        # Si la dirección es muy larga, dividirla; si no, usar la primera parte y dejar la segunda vacía
        if len(direccion_completa) > 50:
            # Dividir aproximadamente por la mitad, buscando un espacio cerca del medio
            mitad = len(direccion_completa) // 2
            # Buscar el espacio más cercano a la mitad
            espacio_izq = direccion_completa.rfind(' ', 0, mitad)
            espacio_der = direccion_completa.find(' ', mitad)
            
            if espacio_izq > 0 and (espacio_der == -1 or espacio_izq > mitad - 20):
                punto_div = espacio_izq + 1
            elif espacio_der > 0:
                punto_div = espacio_der + 1
            else:
                punto_div = mitad
            
            direccion_1 = direccion_completa[:punto_div].strip()
            direccion_2 = direccion_completa[punto_div:].strip()
        else:
            direccion_1 = direccion_completa
            direccion_2 = ""
        
        # TELF: teléfono del cliente
        telefono = ""
        if client.phones and isinstance(client.phones, list) and len(client.phones) > 0:
            primary_index = client.primary_phone_index if client.primary_phone_index is not None else 0
            if primary_index < len(client.phones):
                phone_str = str(client.phones[primary_index]).strip()
                # Remover caracteres no numéricos
                telefono = ''.join(filter(str.isdigit, phone_str))
        elif client.phone:
            phone_str = str(client.phone).strip()
            telefono = ''.join(filter(str.isdigit, phone_str))
        
        # CIUDAD: ciudad del cliente (puede estar en addresses o en province/canton)
        ciudad = ""
        if client.canton:
            ciudad = client.canton.strip()
        elif client.province:
            ciudad = client.province.strip()
        
        # NUM FAC / NV: número de factura o nota de venta (duplicado)
        num_fac_nv = document_number.strip() if document_number else ""
        
        # NUM FAC / NV: duplicado
        num_fac_nv_2 = num_fac_nv
        
        # VALOR: valor en centavos (duplicado)
        valor_2 = valor_str
        
        # NA: campos por defecto
        na_1 = "NA"
        na_2 = "NA"
        na_3 = "NA"
        
        # 0: valor por defecto
        cero = "0"
        
        # NA: campos adicionales por defecto
        na_4 = "NA"
        na_5 = "NA"
        
        # Construir la línea completa separada por tabs
        # Formato según ejemplo: CO	CTA EMPRESA	SECUENCIAL	SECUENCIAL DE FC/NV	CEDULA	USD	VALOR	CTA	COD. BANC	AHO	CUENTA	C	CED/RUC/PAS	NOMBRE	DIRECCION	TELF	CIUDAD	NUM FAC/NV	NUM FAC/NV	VALOR	NA	NA	NA	0	NA	NA
        line = "\t".join([
            co,
            cta_empresa,
            secuencial_str,
            secuencial_fc_nv,
            cedula,
            moneda,
            valor_str,
            cta,
            cod_banc,
            tipo_cuenta,
            cuenta,
            tipo_id,
            identificacion,
            nombre_cliente,
            direccion_1,
            direccion_2,
            telefono,
            ciudad,
            num_fac_nv,
            num_fac_nv_2,
            valor_2,
            na_1,
            na_2,
            na_3,
            cero,
            na_4,
            na_5
        ])
        
        return line

    async def _get_guayaquil_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[str]:
        """Genera las líneas de cobro para Banco de Guayaquil
        Formato separado por tabs según especificación del banco
        """
        
        # Obtener la empresa para obtener la cuenta bancaria
        company_result = await self.db.execute(
            select(Company).where(Company.id == company_id)
        )
        company = company_result.scalar_one_or_none()
        if not company:
            raise NotFoundException("Company not found")
        
        # Obtener la cuenta bancaria de la empresa para este banco
        bank_account_result = await self.db.execute(
            select(BankAccount).where(
                and_(
                    BankAccount.company_id == company_id,
                    BankAccount.bank_name.ilike(f"%{bank.name}%")
                )
            ).limit(1)
        )
        company_bank_account = bank_account_result.scalar_one_or_none()
        company_account_number = company_bank_account.account_number if company_bank_account else ""
        
        # Verificar el type_gestion del banco
        type_gestion = bank.type_gestion or ""
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        interbank_relations_map = {}
        
        if type_gestion.lower() == "propio":
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            interbank_relations = await self.db.execute(
                select(BankInterbank).options(
                    selectinload(BankInterbank.bank)
                ).where(
                    and_(
                        BankInterbank.bank_id == bank_id,
                        BankInterbank.is_active == True
                    )
                )
            )
            relations = interbank_relations.scalars().all()
            
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
                interbank_relations_map[relation.id] = relation
        else:
            valid_bank_ids = [bank_id]
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).options(
            selectinload(AccountReceivable.client),
            selectinload(AccountReceivable.invoice),
            selectinload(AccountReceivable.sales_note)
        ).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta,
                AccountReceivable.balance > 0
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Agrupar receivables por invoice_id o sales_note_id para contar cuotas
        receivables_by_document = {}
        for rec in receivables:
            if rec.invoice_id:
                key = f"invoice_{rec.invoice_id}"
            elif rec.sales_note_id:
                key = f"sales_note_{rec.sales_note_id}"
            else:
                continue
            
            if key not in receivables_by_document:
                receivables_by_document[key] = []
            receivables_by_document[key].append(rec)
        
        collection_lines = []
        secuencial = 1  # Contador secuencial para cada línea
        
        # Procesar cada cuota
        for receivable in receivables:
            # Obtener cliente
            client = receivable.client
            if not client:
                continue
            
            # Determinar si es factura o nota de venta
            invoice = receivable.invoice
            sales_note = receivable.sales_note
            document_number = None
            document_type = None
            total_cuotas = 0
            cuota_actual = 1
            
            if invoice:
                document_number = invoice.invoice_number
                document_type = "Factura"
                # Contar cuotas de esta factura y determinar cuota actual
                key = f"invoice_{invoice.id}"
                if key in receivables_by_document:
                    sorted_receivables = sorted(
                        receivables_by_document[key],
                        key=lambda r: r.date_due if r.date_due else date.today()
                    )
                    total_cuotas = len(sorted_receivables)
                    for idx, rec in enumerate(sorted_receivables, 1):
                        if rec.id == receivable.id:
                            cuota_actual = idx
                            break
            elif sales_note:
                document_number = sales_note.sales_note_number
                document_type = "Nota"
                # Contar cuotas de esta nota de venta y determinar cuota actual
                key = f"sales_note_{sales_note.id}"
                if key in receivables_by_document:
                    sorted_receivables = sorted(
                        receivables_by_document[key],
                        key=lambda r: r.date_due if r.date_due else date.today()
                    )
                    total_cuotas = len(sorted_receivables)
                    for idx, rec in enumerate(sorted_receivables, 1):
                        if rec.id == receivable.id:
                            cuota_actual = idx
                            break
            else:
                continue
            
            if not document_number:
                continue
            
            # Obtener cuentas bancarias del cliente según type_gestion
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ])
            ]
            
            # Construir condiciones de búsqueda según type_gestion
            if type_gestion.lower() == "propio":
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            elif type_gestion.lower() == "interbancario":
                if valid_bank_interbank_ids:
                    account_conditions.append(
                        or_(
                            ClientBankAccount.bank_id.in_(valid_bank_ids),
                            ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)
                        )
                    )
                else:
                    account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            else:
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code)
                    bank_code = ""
                    if type_gestion.lower() == "interbancario":
                        if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                            relation = interbank_relations_map[account.bank_interbank_id]
                            if relation and relation.bce_code:
                                bank_code = str(relation.bce_code).strip()
                        elif account.bank_interbank:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                    elif account.bank_interbank:
                        bce_code = getattr(account.bank_interbank, 'bce_code', None)
                        if bce_code:
                            bank_code = str(bce_code).strip()
                    
                    # Si no hay código de banco, usar un valor por defecto para Guayaquil
                    if not bank_code:
                        bank_code = "017"  # Código por defecto para Guayaquil
                    
                    # Generar línea de cobro
                    line = self._generate_guayaquil_collection_line(
                        receivable=receivable,
                        client=client,
                        account_number=account_number,
                        bank_code=bank_code,
                        document_number=document_number,
                        document_type=document_type,
                        company_account_number=company_account_number,
                        secuencial=secuencial,
                        account=account,
                        total_cuotas=total_cuotas,
                        cuota_actual=cuota_actual
                    )
                    if line:
                        collection_lines.append(line)
                        secuencial += 1
        
        return collection_lines

    def _generate_guayaquil_collection_line(
        self,
        receivable: AccountReceivable,
        client: Client,
        account_number: str,
        bank_code: str,
        document_number: str,
        document_type: str,
        company_account_number: str,
        secuencial: int,
        account: ClientBankAccount,
        total_cuotas: int,
        cuota_actual: int
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco de Guayaquil
        Formato separado por tabs según especificación del banco
        """
        
        # VALOR: monto de la cuota (balance)
        valor = float(receivable.balance or 0)
        if valor <= 0:
            return None
        
        # Formatear valor sin decimales (en centavos)
        valor_centavos = int(round(valor * 100))
        valor_str = str(valor_centavos)
        
        # 1. Código Orientación (2): "CO"
        codigo_orientacion = "CO"
        
        # 2. Cuenta Empresa (20): número de cuenta de la empresa (sin padding)
        cuenta_empresa = "00041320907"
        
        # 3. Secuencial (16): número secuencial (sin padding)
        secuencial_str = str(secuencial)
        
        # 4. Comprobante de Cobro (20): número de factura/nota sin guiones (sin padding)
        invoice_number_clean = re.sub(r'[^\d]', '', document_number) if document_number else ""
        comprobante_cobro = invoice_number_clean[:20] if invoice_number_clean else ""
        
        # 5. Contrapartida (20): identificación del cliente (sin padding)
        contrapartida = client.identification[:20] if client.identification else ""
        
        # 6. Moneda (3): "USD"
        moneda = "USD"
        
        # 7. Valor (13): valor en centavos (sin ceros a la izquierda excesivos, solo el número)
        valor_formato = valor_str
        
        # 8. Forma de Cobro (3): "CTA"
        forma_cobro = "CTA"
        
        # 9. Codigo de Banco (10): código del banco (ej: 00017 para Guayaquil, 5 caracteres con ceros a la izquierda)
        # Formato: 5 dígitos con ceros a la izquierda
        if bank_code:
            # Si el código tiene menos de 5 dígitos, rellenar con ceros a la izquierda
            codigo_banco = bank_code.zfill(5)
        else:
            codigo_banco = "00017"  # Código por defecto para Guayaquil
        
        # 10. Tipo de Cuenta (3): AHO o CTE
        tipo_cuenta = "CTE"  # Por defecto Cuenta Corriente
        if account.account_type:
            account_type_lower = str(account.account_type).lower().strip()
            if "ahorro" in account_type_lower or "savings" in account_type_lower:
                tipo_cuenta = "AHO"
            elif "corriente" in account_type_lower or "checking" in account_type_lower:
                tipo_cuenta = "CTE"
        
        # 11. Numero de Cuenta (34): número de cuenta del cliente (sin padding)
        numero_cuenta = account_number[:34] if account_number else ""
        
        # 12. Tipo ID Cliente (1): C, R, o P
        tipo_id = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            identification = client.identification or ""
            if len(identification) == 10:
                tipo_id = "C"
            elif len(identification) > 10:
                tipo_id = "P"
        
        # 13. Numero ID Cliente (14): identificación (sin padding)
        numero_id = client.identification[:14] if client.identification else ""
        
        # 14. Nombre del Cliente (40): nombre normalizado (sin padding)
        nombre_cliente = ""
        if client.business_name:
            nombre_cliente = client.business_name
        else:
            nombre_cliente = client.full_name or ""
        nombre_cliente = normalizar_nombre_cliente(nombre_cliente)
        nombre_cliente = nombre_cliente[:40] if nombre_cliente else ""
        
        # 15. Dirección (40): opcional (sin padding, vacío si no hay)
        direccion = ""
        if client.addresses and isinstance(client.addresses, list) and len(client.addresses) > 0:
            primary_index = client.primary_address_index if client.primary_address_index is not None else 0
            if primary_index < len(client.addresses):
                direccion = str(client.addresses[primary_index]).strip()
        elif client.address:
            direccion = client.address.strip()
        direccion = normalizar_nombre_cliente(direccion)
        direccion = direccion[:40] if direccion else ""
        
        # 16. Ciudad (20): opcional (sin padding, vacío si no hay)
        ciudad = ""
        if client.canton:
            ciudad = client.canton.strip()
        elif client.province:
            ciudad = client.province.strip()
        ciudad = normalizar_nombre_cliente(ciudad)
        ciudad = ciudad[:20] if ciudad else ""
        
        # 17. Teléfono (20): opcional (sin padding, vacío si no hay)
        telefono = ""
        if client.phones and isinstance(client.phones, list) and len(client.phones) > 0:
            primary_index = client.primary_phone_index if client.primary_phone_index is not None else 0
            if primary_index < len(client.phones):
                phone_str = str(client.phones[primary_index]).strip()
                telefono = ''.join(filter(str.isdigit, phone_str))
        elif client.phone:
            phone_str = str(client.phone).strip()
            telefono = ''.join(filter(str.isdigit, phone_str))
        telefono = telefono[:20] if telefono else ""
        
        # 18. Localidad de pago / cobro (20): opcional (vacío)
        localidad = ""
        
        # 19. Referencia (200): "Factura No. XXX Y/Z" o "Nota No. XXX Y/Z" (sin padding)
        if document_type == "Factura":
            referencia = f"Factura No. {document_number} {cuota_actual}/{total_cuotas}"
        else:
            referencia = f"Nota No. {document_number} {cuota_actual}/{total_cuotas}"
        referencia = referencia[:200] if referencia else ""
        
        # 20. Referencia Adicional | Email (100): email del cliente (sin padding)
        email = ""
        if client.emails and isinstance(client.emails, list) and len(client.emails) > 0:
            primary_index = client.primary_email_index if client.primary_email_index is not None else 0
            if primary_index < len(client.emails):
                email = str(client.emails[primary_index]).strip()
        elif client.email:
            email = client.email.strip()
        email = email[:100] if email else ""
        
        # 21. Número Factura (200): número de factura sin guiones (sin padding)
        numero_factura = invoice_number_clean[:200] if invoice_number_clean else ""
        
        # Construir la línea completa separada por tabs
        line = "\t".join([
            codigo_orientacion,
            cuenta_empresa,
            secuencial_str,
            comprobante_cobro,
            contrapartida,
            moneda,
            valor_formato,
            forma_cobro,
            codigo_banco,
            tipo_cuenta,
            numero_cuenta,
            tipo_id,
            numero_id,
            nombre_cliente,
            direccion,
            ciudad,
            telefono,
            localidad,
            referencia,
            email,
            numero_factura
        ])
        
        return line

    async def _get_pichincha_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[str]:
        """Genera las líneas de cobro para Banco Pichincha según formato CM SHORT
        Incluye todos los clientes con cuentas de Pichincha (directas o interbancarias)
        """
        
        # Obtener todos los interbancarios que tengan "pichincha" en el nombre
        # Esto incluye tanto los relacionados con este banco como cualquier otro interbancario de Pichincha
        all_interbank_relations = await self.db.execute(
            select(BankInterbank).options(
                selectinload(BankInterbank.bank)
            ).where(
                and_(
                    BankInterbank.is_active == True,
                    BankInterbank.name.ilike("%pichincha%")
                )
            )
        )
        pichincha_interbanks = all_interbank_relations.scalars().all()
        
        # Crear mapa de interbancarios para obtener bce_code
        interbank_relations_map = {}
        valid_bank_interbank_ids = []
        for relation in pichincha_interbanks:
            valid_bank_interbank_ids.append(relation.id)
            interbank_relations_map[relation.id] = relation
        
        # Obtener facturas autorizadas en el rango de fechas
        invoice_query = select(Invoice).options(
            selectinload(Invoice.client),
            selectinload(Invoice.items)
        ).join(
            Client, Invoice.client_id == Client.id
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            invoice_query = invoice_query.where(Client.category_id == category_id)
        
        invoice_result = await self.db.execute(invoice_query)
        invoices = invoice_result.scalars().all()
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Crear diccionario de cuotas por invoice_id
        receivables_by_invoice = {}
        for rec in receivables:
            if rec.invoice_id:
                if rec.invoice_id not in receivables_by_invoice:
                    receivables_by_invoice[rec.invoice_id] = []
                receivables_by_invoice[rec.invoice_id].append(rec)
        
        collection_lines = []
        
        # Procesar cada factura
        for invoice in invoices:
            # Obtener cliente
            client = invoice.client
            
            if not client:
                continue
            
            # Obtener cuentas bancarias del cliente: directas de Pichincha o interbancarias con nombre Pichincha
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ]),
                or_(
                    ClientBankAccount.bank_id == bank_id,  # Cuentas directas de Pichincha
                    ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)  # Cuentas interbancarias de Pichincha
                )
            ]
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code) si es interbancario
                    bank_code = ""
                    if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                        # Si tiene interbancario de Pichincha, obtener su código BCE
                        relation = interbank_relations_map[account.bank_interbank_id]
                        if relation and relation.bce_code:
                            bank_code = str(relation.bce_code).strip()
                    elif account.bank_interbank:
                        # Si tiene interbancario cargado, verificar si es Pichincha y obtener código
                        bank_name_lower = account.bank_interbank.name.lower() if account.bank_interbank.name else ""
                        if "pichincha" in bank_name_lower:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                            else:
                                bank_code = "10"  # Código por defecto para Pichincha
                    
                    # Mapear tipo de cuenta
                    account_type = "CTE"  # Por defecto Cuenta Corriente
                    if account.account_type:
                        account_type_lower = str(account.account_type).lower().strip()
                        if "ahorro" in account_type_lower or "savings" in account_type_lower:
                            account_type = "AHO"
                        elif "corriente" in account_type_lower or "checking" in account_type_lower:
                            account_type = "CTE"
                        elif "virtual" in account_type_lower:
                            account_type = "VIR"
                    
                    # Calcular valores de IVA y bases imponibles
                    receivables = receivables_by_invoice.get(invoice.id, [])
                    
                    # Cargar items de la factura si no están cargados
                    if not invoice.items:
                        items_result = await self.db.execute(
                            select(InvoiceItem).where(InvoiceItem.invoice_id == invoice.id)
                        )
                        items = items_result.scalars().all()
                    else:
                        items = invoice.items
                    
                    # Obtener información adicional para el formato
                    company_account = "2100215153"  # CUENTA EMPRESA
                    sequence = "1"  # SECUENCIA - valor por defecto
                    # CODIGO CLIENTE: generar código de 4 dígitos basado en el ID del cliente
                    # Usar módulo 10000 para asegurar 4 dígitos
                    if client.id:
                        client_code = str((client.id % 10000)).zfill(4)
                    else:
                        client_code = "0000"
                    
                    # Obtener información de dirección y teléfono del cliente
                    client_address = ""
                    if client.addresses and isinstance(client.addresses, list) and len(client.addresses) > 0:
                        primary_idx = client.primary_address_index if client.primary_address_index is not None else 0
                        if 0 <= primary_idx < len(client.addresses):
                            client_address = client.addresses[primary_idx]
                    elif client.address:
                        client_address = client.address
                    
                    client_phone = ""
                    if client.phones and isinstance(client.phones, list) and len(client.phones) > 0:
                        primary_idx = client.primary_phone_index if client.primary_phone_index is not None else 0
                        if 0 <= primary_idx < len(client.phones):
                            client_phone = client.phones[primary_idx]
                    elif client.phone:
                        client_phone = client.phone
                    
                    client_canton = client.canton or ""
                    matris_empresa = client_canton or ""  # MATRIS EMPRESA - usar canton del cliente
                    
                    # Calcular información de cuotas para "FAC / NV + NUMERO FAC"
                    total_cuotas = len(receivables) if receivables else 1
                    cuota_actual = 1  # Por defecto 1, se puede calcular si hay receivables
                    if receivables and len(receivables) > 0:
                        # Ordenar receivables por fecha de vencimiento
                        sorted_receivables = sorted(receivables, key=lambda r: r.date_due if r.date_due else date.today())
                        # Encontrar la posición de la primera cuota con balance
                        for idx, rec in enumerate(sorted_receivables, 1):
                            if rec.balance and rec.balance > 0:
                                cuota_actual = idx
                                break
                    
                    line = self._generate_pichincha_collection_line(
                        invoice=invoice,
                        client=client,
                        account_number=account_number,
                        account_type=account_type,
                        receivables=receivables,
                        items=items,
                        company_account=company_account,
                        sequence=sequence,
                        client_code=client_code,
                        client_address=client_address,
                        client_phone=client_phone,
                        matris_empresa=matris_empresa,
                        total_cuotas=total_cuotas,
                        cuota_actual=cuota_actual,
                        bank_code=bank_code
                    )
                    if line:
                        collection_lines.append(line)
        
        return collection_lines

    def _generate_pichincha_collection_line(
        self,
        invoice: Invoice,
        client: Client,
        account_number: str,
        account_type: str,
        receivables: List[AccountReceivable],
        items: List[InvoiceItem],
        company_account: str = "",
        sequence: str = "1",
        client_code: str = "",
        client_address: str = "",
        client_phone: str = "",
        matris_empresa: str = "",
        total_cuotas: int = 1,
        cuota_actual: int = 1,
        bank_code: str = ""
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco Pichincha según formato tabulado"""
        
        # Calcular el valor total
        # Si hay cuotas, usar el balance de las cuotas, sino usar el total de la factura
        total_amount = Decimal("0")
        if receivables:
            for rec in receivables:
                total_amount += rec.balance or Decimal("0")
        else:
            total_amount = invoice.total_amount or Decimal("0")
        
        # Si el monto es 0 o negativo, no generar línea
        if total_amount <= 0:
            return None
        
        # Obtener nombre del cliente
        nombre_cliente = ""
        if client.business_name:
            nombre_cliente = client.business_name
        else:
            nombre_cliente = client.full_name or ""
        
        # Normalizar nombre del cliente (mayúsculas, sin tildes, sin caracteres especiales excepto ñ)
        nombre_cliente = normalizar_nombre_cliente(nombre_cliente)
        
        # Obtener identificación del cliente
        cedula_ruc_pas = client.identification or ""
        
        # Determinar C/P/R (C=Cédula, R=RUC, P=Pasaporte)
        cpr = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            if len(cedula_ruc_pas) == 10:
                cpr = "C"
            elif len(cedula_ruc_pas) > 10:
                cpr = "P"
            else:
                cpr = "N"
        elif not cedula_ruc_pas:
            cpr = "N"
        
        # Obtener número de factura
        invoice_number = invoice.invoice_number or ""
        
        # Formatear valor como entero (sin decimales para el formato tabulado)
        valor_str = str(int(total_amount))
        
        # Construir "FAC / NV + NUMERO FAC" (ejemplo: "FAC 001-003-000000952 4/15")
        fac_nv_numero = f"FAC {invoice_number} {cuota_actual}/{total_cuotas}" if invoice_number else ""
        
        # Construir la línea según el formato tabulado
        # Formato: CO	CUENTA EMPRESA	SECUENCIA	CODIGO CLIENTE	CEDULA/RUC/PAS	MONEDA	VALOR	CUENTA	CODIGO BANCO	AHO/CTE	CUENTA CLIENTE	C/P/R	CEDULA	NOMBRE Y APELLIDOS	DIRECCION	CANTON	TELEFONO	MATRIS EMPRESA	(vacío)	NUM FC / NV	FAC / NV + NUMERO FAC	NUM FC / NV	(varios vacíos)
        
        campos = []
        
        # 0: CO
        campos.append("CO")
        
        # 1: CUENTA EMPRESA
        campos.append("2100215153")
        
        # 2: SECUENCIA
        campos.append(sequence)
        
        # 3: CODIGO CLIENTE (4 dígitos)
        campos.append(client_code)
        
        # 4: CEDULA / RUC /PAS
        campos.append(cedula_ruc_pas)
        
        # 5: MONEDA
        campos.append("USD")
        
        # 6: VALOR
        campos.append(valor_str + "00")
        
        # 7: CUENTA
        campos.append("CTA")
        
        # 8: CODIGO BANCO (si es interbancario, usar el código; si no, vacío)
        campos.append(bank_code if bank_code else "10")
        
        # 9: AHO/CTE
        campos.append(account_type)
        
        # 10: CUENTA CLIENTE
        campos.append(account_number)
        
        # 11: C/P/R
        campos.append(cpr)
        
        # 12: CEDULA
        campos.append(cedula_ruc_pas)
        
        # 13: NOMBRE Y APELLIDOS
        campos.append(nombre_cliente)
        
        # 14: DIRECCION (normalizada: mayúsculas, sin tildes, sin comas, sin puntos, respetando ñ)
        direccion_normalizada = normalizar_nombre_cliente(client_address) if client_address else ""
        campos.append(direccion_normalizada)
        
        # 15: CANTON (normalizada: mayúsculas, sin tildes, sin comas, sin puntos, respetando ñ)
        canton_normalizado = normalizar_nombre_cliente(client.canton) if client.canton else ""
        campos.append(canton_normalizado)
        
        # 16: TELEFONO
        campos.append(client_phone)
        
        # 17: MATRIS EMPRESA (normalizada: mayúsculas, sin tildes, sin comas, sin puntos, respetando ñ)
        matris_normalizada = normalizar_nombre_cliente(matris_empresa) if matris_empresa else ""
        campos.append(matris_normalizada)
        
        # 18: (vacío)
        campos.append("")
        
        # 19: NUM FC / NV
        campos.append(invoice_number)
        
        # 20: FAC / NV + NUMERO FAC
        campos.append(fac_nv_numero)
        
        # 21: NUM FC / NV
        campos.append(invoice_number)
        
        # Campos vacíos adicionales al final (hasta 72 campos totales)
        num_campos_adicionales = max(0, 72 - len(campos))
        for _ in range(num_campos_adicionales):
            campos.append("")
        
        # Unir con tabs
        return "\t".join(campos)

    def _format_amount_13_2(self, amount: Decimal) -> str:
        """Formatea el monto como 13 enteros + 2 decimales sin separadores"""
        amount_str = f"{amount:.2f}"
        amount_str = amount_str.replace(".", "")
        amount_str = amount_str.replace("-", "")
        amount_str = amount_str.zfill(15)
        return amount_str[:15]

    def _format_amount_7_2(self, amount: Decimal) -> str:
        """Formatea el monto como 7 enteros + 2 decimales sin separadores"""
        amount_str = f"{amount:.2f}"
        amount_str = amount_str.replace(".", "")
        amount_str = amount_str.replace("-", "")
        amount_str = amount_str.zfill(9)
        return amount_str[:9]

    def _format_amount_8_2(self, amount: Decimal) -> str:
        """Formatea el monto como 8 enteros + 2 decimales sin separadores"""
        amount_str = f"{amount:.2f}"
        amount_str = amount_str.replace(".", "")
        amount_str = amount_str.replace("-", "")
        amount_str = amount_str.zfill(10)
        return amount_str[:10]

    def _format_amount_11_2(self, amount: Decimal) -> str:
        """Formatea el monto como 11 enteros + 2 decimales sin separadores (13 caracteres total)"""
        amount_str = f"{amount:.2f}"
        amount_str = amount_str.replace(".", "")
        amount_str = amount_str.replace("-", "")
        amount_str = amount_str.zfill(13)
        return amount_str[:13]

    async def _calculate_categories_totals(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int,
        category_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Calcula el total adeudado por categoría de clientes en el rango de fechas
        Solo cuenta clientes que tienen cuentas bancarias del banco especificado.
        Usa la misma lógica que las líneas de cobro: facturas con issue_date en el rango
        y calcula el valor usando receivables si existen, o el total de la factura"""
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion (igual que en collections)
        type_gestion = bank.type_gestion or ""
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        
        if type_gestion.lower() == "propio":
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            interbank_relations = await self.db.execute(
                select(BankInterbank).where(
                    and_(
                        BankInterbank.bank_id == bank_id,
                        BankInterbank.is_active == True
                    )
                )
            )
            relations = interbank_relations.scalars().all()
            
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
        else:
            valid_bank_ids = [bank_id]

        # Lógica específica para Pichincha: incluir interbancarios con nombre "pichincha"
        # Esto alinea la lógica con _get_pichincha_collections
        if "pichincha" in bank.name.lower():
            pichincha_interbanks = await self.db.execute(
                select(BankInterbank).where(
                    and_(
                        BankInterbank.is_active == True,
                        BankInterbank.name.ilike("%pichincha%")
                    )
                )
            )
            pichincha_relations = pichincha_interbanks.scalars().all()
            for relation in pichincha_relations:
                if relation.id not in valid_bank_interbank_ids:
                    valid_bank_interbank_ids.append(relation.id)
        
        # Obtener IDs de clientes que tienen cuentas bancarias del banco especificado
        account_conditions = [
            ClientBankAccount.status.in_([
                ClientBankAccountStatus.active,
                ClientBankAccountStatus.authorized
            ])
        ]
        
        # Si hay interbancarios válidos (ya sea por type_gestion o por lógica Pichincha), incluirlos
        if valid_bank_interbank_ids:
            account_conditions.append(
                or_(
                    ClientBankAccount.bank_id.in_(valid_bank_ids),
                    ClientBankAccount.bank_interbank_id.in_(valid_bank_interbank_ids)
                )
            )
        else:
            account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
        accounts_query = select(ClientBankAccount.client_id).where(and_(*account_conditions)).distinct()
        accounts_result = await self.db.execute(accounts_query)
        client_ids_with_accounts = {row[0] for row in accounts_result.all()}
        
        # Si no hay clientes con cuentas del banco, retornar lista vacía
        if not client_ids_with_accounts:
            return []
        
        # Obtener facturas autorizadas en el rango de fechas solo de clientes con cuentas del banco
        invoice_query = select(
            Invoice,
            Client,
            Category.id.label('category_id'),
            Category.name.label('category_name')
        ).join(
            Client, Invoice.client_id == Client.id
        ).outerjoin(
            Client.category
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta,
                Client.id.in_(client_ids_with_accounts)  # Solo clientes con cuentas del banco
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            invoice_query = invoice_query.where(Client.category_id == category_id)
        
        invoice_result = await self.db.execute(invoice_query)
        invoices_data = invoice_result.all()
        
        # Obtener todas las cuotas (AccountReceivable) relacionadas con estas facturas
        # Usamos date_due en el rango para obtener las cuotas relevantes
        receivables_query = select(AccountReceivable).join(
            Client, AccountReceivable.client_id == Client.id
        ).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta,
                AccountReceivable.invoice_id.isnot(None),
                AccountReceivable.client_id.in_(client_ids_with_accounts)  # Solo clientes con cuentas del banco
            )
        )
        
        # Filtrar por categoría si se especifica
        if category_id is not None:
            receivables_query = receivables_query.where(Client.category_id == category_id)
        receivables_result = await self.db.execute(receivables_query)
        receivables = receivables_result.scalars().all()
        
        # Crear diccionario de cuotas por invoice_id
        receivables_by_invoice = {}
        for rec in receivables:
            if rec.invoice_id:
                if rec.invoice_id not in receivables_by_invoice:
                    receivables_by_invoice[rec.invoice_id] = []
                receivables_by_invoice[rec.invoice_id].append(rec)
        
        # Agrupar por categoría y sumar los valores
        # Usar un diccionario que mapea category_id a un dict con total y un set de client_ids únicos
        categories_totals: Dict[int, Dict[str, Any]] = {}
        
        for row in invoices_data:
            invoice = row[0]
            client = row[1]
            category_db_id = row[2]  # category_id de la tabla Category
            category_name = row[3]  # category_name
            
            if not client:
                continue
            
            # Verificar que el cliente tenga cuenta del banco (doble verificación)
            if client.id not in client_ids_with_accounts:
                continue
            
            # Obtener categoría del cliente
            if category_db_id is None:
                category_id = 0
                category_name = "Sin categoría"
            else:
                category_id = category_db_id
            
            # Calcular el valor total usando la misma lógica que las líneas de cobro
            # Si hay cuotas, usar el balance de las cuotas, sino usar el total de la factura
            receivables = receivables_by_invoice.get(invoice.id, [])
            total_amount = Decimal("0")
            if receivables:
                for rec in receivables:
                    total_amount += rec.balance or Decimal("0")
            else:
                total_amount = invoice.total_amount or Decimal("0")
            
            # Si el monto es 0 o negativo, no contar
            if total_amount <= 0:
                continue
            
            # Inicializar la categoría si no existe
            if category_id not in categories_totals:
                categories_totals[category_id] = {
                    "category_id": category_id,
                    "category_name": category_name,
                    "total": Decimal("0"),
                    "client_ids": set()  # Set para rastrear clientes únicos
                }
            
            # Sumar el valor de la factura
            categories_totals[category_id]["total"] += total_amount
            
            # Agregar el cliente al set de clientes únicos de esta categoría
            categories_totals[category_id]["client_ids"].add(client.id)
        
        # Convertir el diccionario a lista, calcular client_count y ordenar por total descendente
        categories_list = []
        for cat_data in categories_totals.values():
            categories_list.append({
                "category_id": cat_data["category_id"],
                "category_name": cat_data["category_name"],
                "total": cat_data["total"],
                "client_count": len(cat_data["client_ids"])
            })
        
        categories_list.sort(key=lambda x: x["total"], reverse=True)
        
        return categories_list

