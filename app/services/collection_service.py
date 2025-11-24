from typing import List, Optional, Dict, Tuple, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date

from app.core.exceptions import NotFoundException
from app.models.bank import Bank, ClientBankAccount, ClientBankAccountStatus, BankInterbank
from app.models.invoice import Invoice, InvoiceStatus, InvoiceItem
from app.models.client import Client
from app.models.receivables import AccountReceivable
from app.models.category import Category


class CollectionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_collections(
        self,
        bank_id: str,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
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
                company_id=company_id
            )
        elif "banecuador" in bank_name_lower:
            collection_lines = await self._get_banecuador_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id
            )
        elif "guayaquil" in bank_name_lower:
            collection_lines = await self._get_guayaquil_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id
            )
        elif "pichincha" in bank_name_lower:
            collection_lines = await self._get_pichincha_collections(
                bank_id=bank_id,
                bank=bank,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                company_id=company_id
            )
        
        # Calcular categorías con totales
        categories = await self._calculate_categories_totals(
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            company_id=company_id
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
        company_id: int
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
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta
            )
        )
        
        invoice_result = await self.db.execute(invoice_query)
        invoices = invoice_result.scalars().all()
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta
            )
        )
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
                    
                    line = self._generate_pacifico_collection_line(
                        invoice=invoice,
                        client=client,
                        account_number=account_number,
                        account_type=account_type,
                        bank_code=bank_code,
                        receivables=receivables,
                        items=items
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
        
        # 32-46: Identificación del Servicio (invoice_number, 15 caracteres)
        identificacion_servicio = (invoice.invoice_number[:15] if invoice.invoice_number else "").ljust(15)
        
        # 47-66: Referencia para el estado de cuenta (20 caracteres)
        # Usar el invoice_number como referencia
        referencia = (invoice.invoice_number[:20] if invoice.invoice_number else "").ljust(20)
        
        # 67-68: Forma de pago (Siempre "CU")
        forma_pago = "CU"
        
        # 69-71: Moneda (Siempre "USD")
        moneda = "USD"
        
        # 72-101: Nombre del Tercero (30 caracteres)
        nombre_tercero = ""
        if client.business_name:
            nombre_tercero = client.business_name[:30]
        else:
            nombre_tercero = client.full_name[:30]
        nombre_tercero = nombre_tercero.ljust(30)
        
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
        valor_iva_servicios = self._format_amount_7_2(iva_services)
        
        # 213-213: Tipo Prestación (Siempre "A")
        tipo_prestacion = "A"
        
        # 214-222: Valor IVA Bienes (7 enteros + 2 decimales sin separador)
        valor_iva_bienes = self._format_amount_7_2(iva_goods)
        
        # 223-232: Valor Base Imponible Servicios (8 enteros + 2 decimales sin separador)
        valor_base_servicios = self._format_amount_8_2(base_services)
        
        # 233-242: Valor Base Imponible Bienes (8 enteros + 2 decimales sin separador)
        valor_base_bienes = self._format_amount_8_2(base_goods)
        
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
            valor_iva_servicios +
            tipo_prestacion +
            valor_iva_bienes +
            valor_base_servicios +
            valor_base_bienes
        )
        
        return line

    async def _get_banecuador_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
    ) -> List[str]:
        """Genera las líneas de cobro para Banco del Ecuador"""
        # TODO: Implementar funcionalidad para Banco del Ecuador
        return []

    async def _get_guayaquil_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
    ) -> List[str]:
        """Genera las líneas de cobro para Banco de Guayaquil"""
        # TODO: Implementar funcionalidad para Banco de Guayaquil
        return []

    async def _get_pichincha_collections(
        self,
        bank_id: str,
        bank: Bank,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
    ) -> List[str]:
        """Genera las líneas de cobro para Banco Pichincha según formato CM SHORT"""
        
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
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta
            )
        )
        
        invoice_result = await self.db.execute(invoice_query)
        invoices = invoice_result.scalars().all()
        
        # Obtener todas las cuotas (AccountReceivable) en el rango de fechas
        receivables_query = select(AccountReceivable).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta
            )
        )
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
                    
                    # Obtener código del banco (bce_code) si es interbancario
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
                    
                    line = self._generate_pichincha_collection_line(
                        invoice=invoice,
                        client=client,
                        account_number=account_number,
                        account_type=account_type,
                        receivables=receivables,
                        items=items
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
        items: List[InvoiceItem]
    ) -> Optional[str]:
        """Genera una línea de cobro para Banco Pichincha según formato CM SHORT (174 caracteres)"""
        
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
        
        # Calcular base imponible (suma de subtotales de todos los items)
        base_imponible = Decimal("0")
        for item in items:
            base_imponible += item.subtotal or Decimal("0")
        
        # Si no hay base imponible, usar el valor total
        if base_imponible <= 0:
            base_imponible = total_amount
        
        # 1-2: Código Orientación (Siempre "CO" para Cobro)
        codigo_orientacion = "CO"
        
        # 3-22: Contrapartida (20 caracteres) - Usar invoice_number
        contrapartida = (invoice.invoice_number[:20] if invoice.invoice_number else "").ljust(20)
        
        # 23-25: Moneda (Siempre "USD")
        moneda = "USD"
        
        # 26-38: Valor (13 caracteres: 11 enteros + 2 decimales sin separador)
        valor = self._format_amount_11_2(total_amount)
        
        # 39-41: Forma de Cobro (Siempre "CTA" para Débito Cuenta)
        forma_cobro = "CTA"
        
        # 42-44: Tipo de Cuenta ("CTE", "AHO", o "VIR")
        tipo_cuenta = account_type
        
        # 45-64: Número de Cuenta (20 caracteres)
        numero_cuenta = (account_number[:20] if account_number else "").ljust(20)
        
        # 65-104: Referencia (40 caracteres) - Opcional, usar invoice_number
        referencia = (invoice.invoice_number[:40] if invoice.invoice_number else "").ljust(40)
        
        # 105-105: Tipo ID Cliente (1 carácter: C, R, P, N)
        tipo_id = "R"  # Por defecto RUC
        if client.client_type and client.client_type.value == "persona_natural":
            # Para persona natural, verificar si es cédula o pasaporte
            identification = client.identification or ""
            if len(identification) == 10:
                tipo_id = "C"
            elif len(identification) > 10:
                tipo_id = "P"
            else:
                tipo_id = "N"
        elif not client.identification:
            tipo_id = "N"
        
        # 106-119: Número ID Cliente (14 caracteres)
        numero_id = (client.identification[:14] if client.identification else "").ljust(14)
        
        # 120-160: Nombre del Cliente (41 caracteres)
        nombre_cliente = ""
        if client.business_name:
            nombre_cliente = client.business_name[:41]
        else:
            nombre_cliente = client.full_name[:41]
        nombre_cliente = nombre_cliente.ljust(41)
        
        # 161-173: Base Imponible (13 caracteres: 11 enteros + 2 decimales sin separador)
        # Campo obligatorio para cobros con débito a cuenta
        base_imponible_str = self._format_amount_11_2(base_imponible)
        
        # Construir la línea completa (174 caracteres)
        line = (
            codigo_orientacion +
            contrapartida +
            moneda +
            valor +
            forma_cobro +
            tipo_cuenta +
            numero_cuenta +
            referencia +
            tipo_id +
            numero_id +
            nombre_cliente +
            base_imponible_str
        )
        
        return line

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
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
    ) -> List[Dict[str, Any]]:
        """Calcula el total adeudado por categoría de clientes en el rango de fechas
        Usa la misma lógica que las líneas de cobro: facturas con issue_date en el rango
        y calcula el valor usando receivables si existen, o el total de la factura"""
        
        # Obtener facturas autorizadas en el rango de fechas (misma lógica que las líneas)
        # con información del cliente y su categoría
        invoice_query = select(
            Invoice,
            Client,
            Category.id.label('category_id'),
            Category.name.label('category_name')
        ).join(
            Client, Invoice.client_id == Client.id
        ).outerjoin(
            Category, Client.category_id == Category.id
        ).where(
            and_(
                Invoice.company_id == company_id,
                Invoice.status == InvoiceStatus.AUTHORIZED,
                Invoice.issue_date >= fecha_desde,
                Invoice.issue_date <= fecha_hasta
            )
        )
        
        invoice_result = await self.db.execute(invoice_query)
        invoices_data = invoice_result.all()
        
        # Obtener todas las cuotas (AccountReceivable) relacionadas con estas facturas
        # Usamos date_due en el rango para obtener las cuotas relevantes
        receivables_query = select(AccountReceivable).where(
            and_(
                AccountReceivable.company_id == company_id,
                AccountReceivable.date_due >= fecha_desde,
                AccountReceivable.date_due <= fecha_hasta,
                AccountReceivable.invoice_id.isnot(None)
            )
        )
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

