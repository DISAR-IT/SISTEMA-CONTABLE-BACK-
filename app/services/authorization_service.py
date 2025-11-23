from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date, datetime

from app.core.exceptions import NotFoundException
from app.models.bank import Bank, ClientBankAccount, ClientBankAccountStatus, BankInterbank
from app.models.invoice import Invoice, InvoiceStatus
from app.models.debit_note import DebitNote
from app.models.client import Client
from app.models.receivables import AccountReceivable


class AuthorizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_authorizations(
        self,
        bank_id: str,
        fecha_desde: date,
        fecha_hasta: date,
        company_id: int
    ) -> List[str]:
        """Genera las líneas de autorización en el formato requerido para Banco Pacífico"""
        
        # Obtener el banco
        bank_result = await self.db.execute(
            select(Bank).where(Bank.id == bank_id)
        )
        bank = bank_result.scalar_one_or_none()
        
        if not bank:
            raise NotFoundException("Banco no encontrado")
        
        # Verificar el type_gestion del banco
        type_gestion = bank.type_gestion or ""
        
        # Verificar si el nombre contiene "Pacifico"
        if "Pacifico" not in bank.name and "Pacífico" not in bank.name:
            # Si no es Pacífico, retornar lista vacía
            return []
        
        # Preparar lista de bank_ids válidos y bank_interbank_ids según type_gestion
        valid_bank_ids = []
        valid_bank_interbank_ids = []
        interbank_relations_map = {}  # Mapa de bank_interbank_id -> BankInterbank para obtener bce_code
        
        if type_gestion.lower() == "propio":
            # Si es propio, solo validar cuentas que coincidan exactamente con el bank_id
            valid_bank_ids = [bank_id]
        elif type_gestion.lower() == "interbancario":
            # Si es interbancario, obtener todas las relaciones interbancarias donde este banco es el origen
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
            
            # Usar el bank_id y también los bank_interbank_ids relacionados
            valid_bank_ids = [bank_id]
            for relation in relations:
                valid_bank_interbank_ids.append(relation.id)
                interbank_relations_map[relation.id] = relation
        else:
            # Por defecto, usar solo el bank_id (lógica actual)
            valid_bank_ids = [bank_id]
        
        # Obtener facturas autorizadas en el rango de fechas
        invoice_query = select(Invoice).options(
            selectinload(Invoice.client).selectinload(Client.invoices),
            selectinload(Invoice.client)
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
        
        # Obtener todas las notas de débito relacionadas en el rango de fechas
        debit_query = select(DebitNote).where(
            and_(
                DebitNote.company_id == company_id,
                DebitNote.issue_date >= fecha_desde,
                DebitNote.issue_date <= fecha_hasta
            )
        )
        debit_result = await self.db.execute(debit_query)
        debit_notes = debit_result.scalars().all()
        
        # Crear diccionario de débitos por invoice_id
        debits_by_invoice = {}
        for dn in debit_notes:
            if dn.invoice_id not in debits_by_invoice:
                debits_by_invoice[dn.invoice_id] = []
            debits_by_invoice[dn.invoice_id].append(dn)
        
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
        
        # Crear diccionario de cuotas por invoice_id (sumando el balance de cada cuota)
        receivables_by_invoice = {}
        for rec in receivables:
            if rec.invoice_id:
                if rec.invoice_id not in receivables_by_invoice:
                    receivables_by_invoice[rec.invoice_id] = []
                receivables_by_invoice[rec.invoice_id].append(rec)
        
        authorization_lines = []
        
        # Procesar cada factura
        for invoice in invoices:
            # Obtener cliente con cuentas bancarias
            client_result = await self.db.execute(
                select(Client).options(
                    selectinload(Client.invoices)
                ).where(Client.id == invoice.client_id)
            )
            client = client_result.scalar_one_or_none()
            
            if not client:
                continue
            
            # Obtener cuentas bancarias del cliente según type_gestion
            # Si es propio, solo buscar cuentas que coincidan con bank_id
            # Si es interbancario, buscar cuentas que coincidan con bank_id o bank_interbank_id
            account_conditions = [
                ClientBankAccount.client_id == client.id,
                ClientBankAccount.status.in_([
                    ClientBankAccountStatus.active,
                    ClientBankAccountStatus.authorized
                ])
            ]
            
            # Construir condiciones de búsqueda según type_gestion
            if type_gestion.lower() == "propio":
                # Solo buscar por bank_id
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            elif type_gestion.lower() == "interbancario":
                # Buscar por bank_id O por bank_interbank_id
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
                # Por defecto, buscar solo por bank_id
                account_conditions.append(ClientBankAccount.bank_id.in_(valid_bank_ids))
            
            account_query = select(ClientBankAccount).options(
                selectinload(ClientBankAccount.bank),
                selectinload(ClientBankAccount.bank_interbank)
            ).where(and_(*account_conditions))
            
            account_result = await self.db.execute(account_query)
            accounts = account_result.scalars().all()
            
            # Si hay cuentas bancarias para este banco, generar una línea por cada cuenta
            if accounts:
                for account in accounts:
                    # Obtener número de cuenta - acceso directo al atributo de la base de datos
                    # El campo account_number es obligatorio en el modelo, así que debe existir
                    account_number = str(account.account_number).strip() if account.account_number else ""
                    
                    # Obtener código del banco (bce_code)
                    bank_code = ""
                    # Si es interbancario, obtener el bce_code desde la relación interbancaria
                    if type_gestion.lower() == "interbancario":
                        # Si la cuenta tiene bank_interbank_id, buscar en el mapa
                        if account.bank_interbank_id and account.bank_interbank_id in interbank_relations_map:
                            relation = interbank_relations_map[account.bank_interbank_id]
                            if relation and relation.bce_code:
                                bank_code = str(relation.bce_code).strip()
                        # Si no, intentar obtenerlo desde bank_interbank de la cuenta
                        elif account.bank_interbank:
                            bce_code = getattr(account.bank_interbank, 'bce_code', None)
                            if bce_code:
                                bank_code = str(bce_code).strip()
                    # Si no es interbancario, intentar obtenerlo desde bank_interbank de la cuenta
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
                    
                    line = self._generate_authorization_line(
                        invoice=invoice,
                        client=client,
                        account_number=account_number,
                        account_type=account_type,
                        bank_code=bank_code,
                        debit_notes=debits_by_invoice.get(invoice.id, []),
                        receivables=receivables_by_invoice.get(invoice.id, []),
                        fecha_desde=fecha_desde,
                        fecha_hasta=fecha_hasta
                    )
                    if line:
                        authorization_lines.append(line)
            # Si no hay cuentas bancarias, NO generar línea (solo generar cuando hay cuentas)
        
        return authorization_lines
    
    def _generate_authorization_line(
        self,
        invoice: Invoice,
        client: Client,
        account_number: str,
        account_type: str,
        bank_code: str,
        debit_notes: List[DebitNote],
        receivables: List[AccountReceivable],
        fecha_desde: date,
        fecha_hasta: date
    ) -> Optional[str]:
        """Genera una línea de autorización según el formato especificado"""
        
        # Calcular el monto según el orden de prioridad:
        # 1. Primero verificar si hay cuotas (AccountReceivable) dentro del intervalo de fechas
        # 2. Si no hay cuotas, verificar si hay débitos dentro del intervalo
        # 3. Si no hay ni cuotas ni débitos, usar el total de la factura
        
        total_amount = Decimal("0")
        
        # Prioridad 1: Sumar el balance de las cuotas en el rango de fechas
        if receivables:
            for rec in receivables:
                # Las receivables ya están filtradas por fecha_due en el rango
                # Sumar el balance (saldo pendiente) de cada cuota
                total_amount += rec.balance or Decimal("0")
        
        # Prioridad 2: Si no hay cuotas, verificar débitos
        if not receivables and debit_notes:
            debits_in_range = [
                dn for dn in debit_notes 
                if fecha_desde <= dn.issue_date <= fecha_hasta
            ]
            if debits_in_range:
                for dn in debits_in_range:
                    total_amount += dn.total_amount or Decimal("0")
        
        # Prioridad 3: Si no hay cuotas ni débitos, usar el total de la factura
        if not receivables and not (debit_notes and any(fecha_desde <= dn.issue_date <= fecha_hasta for dn in debit_notes)):
            total_amount = invoice.total_amount or Decimal("0")
        
        # Si el monto es 0 o negativo, no generar línea
        if total_amount <= 0:
            return None
        
        # 1-1: Tipo Archivo (Siempre "1")
        tipo_archivo = "1"
        
        # 2-4: Transacción (Siempre "AUT")
        transaccion = "AUT"
        
        # 5-6: Código de Servicio (Siempre "CI")
        codigo_servicio = "CI"
        
        # 7-8: Tipo de Cuenta ("00" o "10")
        tipo_cuenta = account_type
        
        # 9-28: Número de cuenta (20 caracteres, rellenar con blancos a la derecha)
        numero_cuenta = (account_number[:20] if account_number else "").ljust(20)
        
        # 29-32: Código del Banco (4 caracteres, rellenar con blancos)
        codigo_banco = (bank_code[:4] if bank_code else "").ljust(4)
        
        # 33-52: Identificación del Servicio (invoice_number, 20 caracteres, rellenar con blancos)
        identificacion_servicio = (invoice.invoice_number[:20] if invoice.invoice_number else "").ljust(20)
        
        # 53-62: Teléfono (10 caracteres, "0" si no tiene)
        telefono = "0"
        if client.phones and isinstance(client.phones, list) and len(client.phones) > 0:
            primary_index = client.primary_phone_index if client.primary_phone_index is not None else 0
            if primary_index < len(client.phones):
                phone_str = str(client.phones[primary_index]).strip()
                # Remover caracteres no numéricos
                phone_digits = ''.join(filter(str.isdigit, phone_str))
                if phone_digits:
                    telefono = phone_digits[:10].ljust(10)
        elif client.phone:
            phone_str = str(client.phone).strip()
            phone_digits = ''.join(filter(str.isdigit, phone_str))
            if phone_digits:
                telefono = phone_digits[:10].ljust(10)
        if telefono == "0":
            telefono = "0".ljust(10)
        
        # 63-64: Forma de pago ("CU": Débitos a Cuentas)
        forma_pago = "CU"
        
        # 65-67: Moneda ("USD": Dólares)
        moneda = "USD"
        
        # 68-117: Dirección de correo (50 caracteres, rellenar con espacios)
        email = ""
        if client.emails and isinstance(client.emails, list) and len(client.emails) > 0:
            primary_index = client.primary_email_index if client.primary_email_index is not None else 0
            if primary_index < len(client.emails):
                email = str(client.emails[primary_index])[:50]
        elif client.email:
            email = str(client.email)[:50]
        email = email.ljust(50)
        
        # 118-132: Monto Máximo (15 caracteres: 13 enteros + 2 decimales, sin separadores)
        # Formato: 000000000001234 (es 12.34)
        monto_maximo = self._format_amount(total_amount)
        
        # 133-140: Fecha Inicio (YYYYMMDD)
        fecha_inicio = fecha_desde.strftime("%Y%m%d")
        
        # 141-148: Fecha Final (YYYYMMDD)
        fecha_final = fecha_hasta.strftime("%Y%m%d")
        
        # Construir la línea completa
        line = (
            tipo_archivo +
            transaccion +
            codigo_servicio +
            tipo_cuenta +
            numero_cuenta +
            codigo_banco +
            identificacion_servicio +
            telefono +
            forma_pago +
            moneda +
            email +
            monto_maximo +
            fecha_inicio +
            fecha_final
        )
        
        return line
    
    def _format_amount(self, amount: Decimal) -> str:
        """Formatea el monto como 13 enteros + 2 decimales sin separadores"""
        # Convertir a string con 2 decimales
        amount_str = f"{amount:.2f}"
        # Remover el punto decimal
        amount_str = amount_str.replace(".", "")
        # Remover el signo negativo si existe (no debería)
        amount_str = amount_str.replace("-", "")
        # Rellenar con ceros a la izquierda hasta 15 caracteres
        amount_str = amount_str.zfill(15)
        # Truncar a 15 caracteres si es más largo
        return amount_str[:15]

