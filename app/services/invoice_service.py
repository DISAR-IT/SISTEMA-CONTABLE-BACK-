from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.invoice import Invoice, InvoiceItem, InvoiceStatus
from app.models.client import Client
from app.models.seller import Seller
from app.models.bank import ClientBankAccount
from app.models.product import Product, ProductStockMovement
from app.models.service import Service
from app.models.payment_form import PaymentForm
from app.models.credit_type import CreditType
from app.models.establishment import Establishment
from app.models.warehouse import Warehouse
from app.models.receivables import AccountReceivable
from app.schemas.invoice import InvoiceCreate, InvoiceUpdate, InvoiceSearch, InvoiceStatusUpdate, InvoiceAuthorizationUpdate
from app.schemas.common import PaginationParams
from app.services.accounting_integration import AccountingIntegrationService
from app.services.receivables_service import ReceivablesService
from app.schemas.receivables import AccountReceivableCreate
from app.services.inventory_service import InventoryService
from app.schemas.stock import StockMovementCreate
from app.models.accounting import JournalEntry
from app.services.invoice_external_signing import spawn_sign_invoice_task


class InvoiceService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    def _zfill3_if_numeric(self, value: Optional[str]) -> str:
        s = str(value or "")
        return s.zfill(3) if s.isdigit() else (s or "001")

    async def _next_invoice_number_from_establishment(self, company_id: int, establishment_id: int) -> str:
        """Genera el siguiente número de factura usando Establishment.invoice_seq.
        Formato: EEE-PPP-SSSSSSSSS
        - EEE: Establishment.code (si es numérico, zfill(3))
        - PPP: Establishment.point_emission (si es numérico, zfill(3))
        - SSSSSSSSS: secuencial (invoice_seq) zfill(9)
        Nota: invoice_seq se incrementa y persiste en establishments.
        """
        # Bloquear fila de establishment para evitar colisiones de secuencial en concurrencia
        est = (await self.db.execute(
            select(Establishment)
            .where(Establishment.id == establishment_id, Establishment.company_id == company_id)
            .with_for_update()
        )).scalar_one_or_none()
        if not est:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")

        estab_code = self._zfill3_if_numeric(getattr(est, "code", None))
        pto_emision = self._zfill3_if_numeric(getattr(est, "point_emission", None))

        # Tomar secuencial entero sin ceros; incrementar y persistir
        current_seq = int(getattr(est, "invoice_seq", 0) or 0)
        next_seq_int = current_seq + 1

        # Asegurar unicidad: si por alguna razón ya existe ese invoice_number, avanzar
        # (p.ej. seed/cambios manuales). Mantener consistencia con invoice_seq.
        while True:
            seq9 = str(next_seq_int).zfill(9)
            candidate = f"{estab_code}-{pto_emision}-{seq9}"
            exists = (await self.db.execute(
                select(Invoice.id).where(
                    Invoice.company_id == company_id,
                    Invoice.establishment_id == establishment_id,
                    Invoice.invoice_number == candidate,
                )
            )).scalar_one_or_none()
            if not exists:
                break
            next_seq_int += 1

        est.invoice_seq = next_seq_int
        self.db.add(est)
        return f"{estab_code}-{pto_emision}-{str(next_seq_int).zfill(9)}"
    
    def _modulo11(self, digits: str) -> str:
        """Calcula el dígito verificador según módulo 11 (patrón SRI)."""
        weights = [2, 3, 4, 5, 6, 7]
        total = 0
        reversed_digits = list(map(int, reversed(digits)))
        for i, num in enumerate(reversed_digits):
            weight = weights[i % len(weights)]
            total += num * weight
        remainder = total % 11
        if remainder == 0:
            return '0'
        elif remainder == 1:
            return '1'
        else:
            return str(11 - remainder)
    
    def _generate_access_code(self, invoice: Invoice) -> str:
        """Genera la clave de acceso siguiendo el patrón de emitir.py con datos del invoice."""
        # Fecha DDMMYYYY
        fecha = invoice.issue_date.strftime("%d%m%Y")
        tipo_comprobante = "01"  # Factura
        # Nota: siguiendo el patrón de emitir.py, usar identificación del cliente
        ruc = (getattr(invoice.client, "identification", "") or "").zfill(13)
        ambiente = "1"  # 1=Pruebas, 2=Producción
        estab = str(invoice.establishment_id).zfill(3)
        pto_emision = "001"
        serie = estab + pto_emision
        secuencial = str(invoice.invoice_number)[-9:].zfill(9)
        tipo_emision = "1"
        codigo_numerico = ''.join(secrets.choice('0123456789') for _ in range(8))
        base = fecha + tipo_comprobante + ruc + ambiente + serie + secuencial + tipo_emision + codigo_numerico
        dv = self._modulo11(base)
        return base + dv
    
    async def get_invoice_by_id(self, invoice_id: int, company_id: int) -> Optional[Invoice]:
        """Obtener factura por ID y empresa"""
        result = await self.db.execute(
            select(Invoice)
            .options(
                selectinload(Invoice.client),
                selectinload(Invoice.seller),
                selectinload(Invoice.category),
                selectinload(Invoice.credit_type),
                selectinload(Invoice.payment_form),
                selectinload(Invoice.created_by_user),
                selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
                selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank_interbank),
                selectinload(Invoice.items).selectinload(InvoiceItem.product),
                selectinload(Invoice.items).selectinload(InvoiceItem.service),
                selectinload(Invoice.journal_entry)
            )
            .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_invoice_by_number(self, invoice_number: str, company_id: int) -> Optional[Invoice]:
        """Obtener factura por número y empresa"""
        result = await self.db.execute(
            select(Invoice).where(Invoice.invoice_number == invoice_number, Invoice.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_invoices(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[InvoiceSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Invoice], int]:
        """Obtener lista de facturas con paginación filtradas por empresa"""
        query = select(Invoice).options(
            selectinload(Invoice.client),
            selectinload(Invoice.seller),
            selectinload(Invoice.category),
            selectinload(Invoice.credit_type),
            selectinload(Invoice.payment_form),
            selectinload(Invoice.created_by_user),
            selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank),
            selectinload(Invoice.client_bank_account).selectinload(ClientBankAccount.bank_interbank),
            selectinload(Invoice.items).selectinload(InvoiceItem.product),
            selectinload(Invoice.items).selectinload(InvoiceItem.service),
            selectinload(Invoice.journal_entry)
        ).where(Invoice.company_id == company_id)
        
        if point_emission_id:
            query = query.where(Invoice.point_emission_id == point_emission_id)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Invoice.invoice_number.ilike(search_term)) |
                    (Invoice.notes.ilike(search_term))
                )
            if search_params.client_id:
                query = query.where(Invoice.client_id == search_params.client_id)
            if search_params.status:
                query = query.where(Invoice.status == search_params.status)
            if search_params.issue_date_from:
                query = query.where(Invoice.issue_date >= search_params.issue_date_from)
            if search_params.issue_date_to:
                query = query.where(Invoice.issue_date <= search_params.issue_date_to)
            if search_params.due_date_from:
                query = query.where(Invoice.due_date >= search_params.due_date_from)
            if search_params.due_date_to:
                query = query.where(Invoice.due_date <= search_params.due_date_to)
            if search_params.is_paid is not None:
                if search_params.is_paid:
                    query = query.where(Invoice.status == InvoiceStatus.PAID)
                else:
                    query = query.where(Invoice.status != InvoiceStatus.PAID)
            if search_params.is_overdue is not None:
                if search_params.is_overdue:
                    query = query.where(
                        Invoice.status.notin_([InvoiceStatus.PAID, InvoiceStatus.CANCELLED]),
                        Invoice.due_date < date.today()
                    )
                else:
                    query = query.where(
                        (Invoice.status.in_([InvoiceStatus.PAID, InvoiceStatus.CANCELLED])) |
                        (Invoice.due_date >= date.today())
                    )
        
        # Contar total evitando cartesian product
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        invoices = result.scalars().all()
        
        return invoices, total
    
    async def create_invoice(self, invoice_data: InvoiceCreate, company_id: int, user_id: int, establishment_id: int, point_emission_id: Optional[int] = None) -> Invoice:
        """Crear nueva factura"""
        # Verificar número de factura único si viene en la petición
        if invoice_data.invoice_number:
            existing_invoice = await self.get_invoice_by_number(invoice_data.invoice_number, company_id)
            if existing_invoice:
                raise ConflictException("El número de factura ya está registrado en esta empresa")
        
        # Verificar que el cliente pertenezca a la empresa
        client_result = await self.db.execute(
            select(Client).where(Client.id == invoice_data.client_id, Client.company_id == company_id)
        )
        client = client_result.scalar_one_or_none()
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        # Verificar que el vendedor pertenezca a la empresa (si se envía)
        if getattr(invoice_data, "seller_id", None) is not None:
            seller_result = await self.db.execute(
                select(Seller).where(Seller.id == invoice_data.seller_id, Seller.company_id == company_id)
            )
            seller = seller_result.scalar_one_or_none()
            if not seller:
                raise NotFoundException("Vendedor no encontrado")
        
        # Validar establecimiento desde contexto
        # Nota: el establecimiento viene del header (punto de emisión)
        establishment = (await self.db.execute(
            select(Establishment).where(
                Establishment.id == establishment_id,
                Establishment.company_id == company_id
            )
        )).scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")

        # Validar forma de pago si se envía
        if getattr(invoice_data, "payment_form_id", None) is not None:
            pf = (await self.db.execute(
                select(PaymentForm).where(PaymentForm.id == invoice_data.payment_form_id, PaymentForm.company_id == company_id)
            )).scalar_one_or_none()
            if not pf:
                raise NotFoundException("Forma de pago no encontrada")
        
        # Validar tipo de crédito si se envía
        if getattr(invoice_data, "credit_type_id", None) is not None:
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == invoice_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")
        
        # Validar cuenta de banco del cliente si se envía
        if getattr(invoice_data, "client_bank_account_id", None) is not None:
            ba = (await self.db.execute(
                select(ClientBankAccount).where(
                    ClientBankAccount.id == invoice_data.client_bank_account_id,
                    ClientBankAccount.client_id == invoice_data.client_id
                )
            )).scalar_one_or_none()
            if not ba:
                raise NotFoundException("Cuenta de banco no encontrada para este cliente")
        
        # Determinar número de factura usando Establishment.invoice_seq
        # (si viene invoice_number en la petición, se respeta)
        invoice_number_to_use = invoice_data.invoice_number or await self._next_invoice_number_from_establishment(company_id, establishment_id)

        # Si hay journal_id, buscarlo y actualizar descripción
        if invoice_data.journal_id:
            journal_query = select(JournalEntry).where(
                JournalEntry.id == invoice_data.journal_id,
                JournalEntry.company_id == company_id
            )
            journal_result = await self.db.execute(journal_query)
            journal_entry = journal_result.scalar_one_or_none()
            
            if not journal_entry:
                raise NotFoundException("Asiento contable no encontrado para esta empresa")
            
            # Actualizar descripción con el número de factura
            current_desc = journal_entry.description or ""
            # Evitar duplicar si ya está (por si acaso reintentos)
            if invoice_number_to_use not in current_desc:
                new_desc = f"{current_desc} - Factura {invoice_number_to_use}" if current_desc else f"Factura {invoice_number_to_use}"
                journal_entry.description = new_desc
                self.db.add(journal_entry)

        # Crear factura
        invoice_dict = invoice_data.model_dump(exclude={'items', 'establishment_id'})
        invoice_dict['invoice_number'] = invoice_number_to_use
        invoice_dict['company_id'] = company_id
        invoice_dict['created_by_user_id'] = user_id
        invoice_dict['establishment_id'] = establishment_id
        invoice_dict['point_emission_id'] = point_emission_id
        # access_code se generará automáticamente cuando el estado pase a 'sent'
        
        # Convertir ice_amount a string si es necesario
        if 'ice_amount' in invoice_dict and invoice_dict['ice_amount'] is not None:
            invoice_dict['ice_amount'] = str(invoice_dict['ice_amount'])
        
        # Crear la factura con los totales enviados desde el frontend
        invoice = Invoice(**invoice_dict)
        self.db.add(invoice)
        await self.db.flush()
        
        # Crear items con los totales enviados desde el frontend (sin afectar stock aún)
        for item_data in invoice_data.items:
            # Verificar producto o servicio si se especifica (pertenencia a la empresa)
            if item_data.product_id:
                product_result = await self.db.execute(
                    select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id)
                )
                product = product_result.scalar_one_or_none()
                if not product:
                    raise NotFoundException(f"Producto con ID {item_data.product_id} no encontrado")
            
            if item_data.service_id:
                service_result = await self.db.execute(
                    select(Service).where(Service.id == item_data.service_id, Service.company_id == company_id)
                )
                service = service_result.scalar_one_or_none()
                if not service:
                    raise NotFoundException(f"Servicio con ID {item_data.service_id} no encontrado")

            # Validar bodega si se especifica en el item
            if item_data.warehouse_id:
                warehouse_result = await self.db.execute(
                    select(Warehouse).where(
                        Warehouse.id == item_data.warehouse_id,
                        Warehouse.company_id == company_id
                    )
                )
                warehouse = warehouse_result.scalar_one_or_none()
                if not warehouse:
                    raise NotFoundException(f"Bodega con ID {item_data.warehouse_id} no encontrada")

            # Crear item con los totales enviados desde el frontend
            item = InvoiceItem(
                invoice_id=invoice.id,
                product_id=item_data.product_id,
                service_id=item_data.service_id,
                warehouse_id=item_data.warehouse_id,
                description=item_data.description,
                quantity=item_data.quantity,
                unit_price=item_data.unit_price,
                discount_percentage=item_data.discount_percentage,
                subtotal=item_data.subtotal,
                iva_amount=item_data.iva_amount,
                ice_amount=item_data.ice_amount,
                irbpnr_amount=item_data.irbpnr_amount,
                total_amount=item_data.total_amount
            )
            self.db.add(item)
        
        await self.db.commit()
        await self.db.refresh(invoice)

        # Generar asiento contable automático para la venta (se mantiene en creación)
        try:
            integration = AccountingIntegrationService(self.db)
            await integration.create_journal_from_invoice(invoice.id, company_id, user_id)
        except Exception as e:
            # No bloquear la creación de factura si falla contabilidad; se puede reintentar
            print(f"[WARN] Error generando asiento contable para factura {invoice.id}: {e}")

        # Nota: la CxC se generará cuando la factura pase a estado 'sent' (no al crear)

        # Obtener la factura creada con sus relaciones
        created_invoice = await self.get_invoice_by_id(invoice.id, company_id)
        return created_invoice
    
    async def update_invoice(self, invoice_id: int, invoice_data: InvoiceUpdate, company_id: int) -> Invoice:
        """Actualizar factura"""
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        # Verificar número de factura único si se está actualizando
        if invoice_data.invoice_number and invoice_data.invoice_number != invoice.invoice_number:
            existing_invoice = await self.get_invoice_by_number(invoice_data.invoice_number, company_id)
            if existing_invoice:
                raise ConflictException("El número de factura ya está registrado en esta empresa")
        
        # Verificar que el cliente pertenezca a la empresa si se está actualizando
        if invoice_data.client_id and invoice_data.client_id != invoice.client_id:
            client_result = await self.db.execute(
                select(Client).where(Client.id == invoice_data.client_id, Client.company_id == company_id)
            )
            client = client_result.scalar_one_or_none()
            if not client:
                raise NotFoundException("Cliente no encontrado")
        
        # Verificar que el vendedor pertenezca a la empresa si se está actualizando
        if invoice_data.seller_id and invoice_data.seller_id != getattr(invoice, "seller_id", None):
            seller_result = await self.db.execute(
                select(Seller).where(Seller.id == invoice_data.seller_id, Seller.company_id == company_id)
            )
            seller = seller_result.scalar_one_or_none()
            if not seller:
                raise NotFoundException("Vendedor no encontrado")
        
        # Validar tipo de crédito si se envía
        if getattr(invoice_data, "credit_type_id", None) is not None and invoice_data.credit_type_id != getattr(invoice, "credit_type_id", None):
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == invoice_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")
        
        # Validar cuenta de banco del cliente si se está actualizando
        if getattr(invoice_data, "client_bank_account_id", None) is not None and invoice_data.client_bank_account_id != getattr(invoice, "client_bank_account_id", None):
            client_id = invoice_data.client_id or invoice.client_id
            ba = (await self.db.execute(
                select(ClientBankAccount).where(
                    ClientBankAccount.id == invoice_data.client_bank_account_id,
                    ClientBankAccount.client_id == client_id
                )
            )).scalar_one_or_none()
            if not ba:
                raise NotFoundException("Cuenta de banco no encontrada para este cliente")
        
        # Actualizar campos
        update_data = invoice_data.model_dump(exclude_unset=True)
        
        # Asegurar que el enum de estado se persista como su valor (minúsculas)
        if 'status' in update_data and isinstance(update_data['status'], InvoiceStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()

        # Convertir ice_amount a string si es necesario
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
        
        if update_data:
            await self.db.execute(
                update(Invoice)
                .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(invoice)
            # Recargar la factura con relaciones para evitar lazy loads fuera del contexto async
            invoice = await self.get_invoice_by_id(invoice_id, company_id)
        
        return invoice

    async def update_invoice_authorization(self, invoice_id: int, company_id: int, data: InvoiceAuthorizationUpdate) -> Invoice:
        """Actualizar solo el campo no_authorization de la factura"""
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        await self.db.execute(
            update(Invoice)
            .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
            .values(**update_data)
        )
        await self.db.commit()
        await self.db.refresh(invoice)
        return invoice
    
    async def update_invoice_status(self, invoice_id: int, status_data: InvoiceStatusUpdate, company_id: int) -> Invoice:
        """Actualizar estado de la factura"""
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")

        previous_status = invoice.status
        
        # Validar transiciones de estado
        if invoice.status == InvoiceStatus.PAID and status_data.status != InvoiceStatus.PAID:
            raise ConflictException("No se puede cambiar el estado de una factura pagada")
        
        if invoice.status == InvoiceStatus.CANCELLED and status_data.status != InvoiceStatus.CANCELLED:
            raise ConflictException("No se puede cambiar el estado de una factura cancelada")
        
        # Actualizar estado
        update_data = status_data.model_dump(exclude_unset=True)
        if 'status' in update_data and isinstance(update_data['status'], InvoiceStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()
        
        # Determinar ambiente de firma (1=pruebas, 2=prod). Default="2"
        environment = "2"
        if getattr(status_data, "ambient", None) is not None:
            environment = str(status_data.ambient)
        
        # Remove ambient from update_data as it's not a DB column
        if 'ambient' in update_data:
            del update_data['ambient']
        
        # Si cambia a 'sent', registrar salidas de stock y crear CxC. La firma/autorización SRI se ejecuta en segundo plano.
        if update_data.get('status') == InvoiceStatus.SENT.value:
            if invoice.status == InvoiceStatus.DRAFT:
                # Construir motivo: FAC {estab}-{pto}-{sec}
                estab = str(invoice.establishment_id).zfill(3)
                pto_emision = "001"
                secuencial = str(invoice.invoice_number)[-9:].zfill(9)
                
                client_name = invoice.client.display_name if invoice.client else ""
                seller_name = invoice.seller.full_name if invoice.seller else ""
                reason = f"FAC {estab}-{pto_emision}-{secuencial} Cliente: {client_name} Vendedor: {seller_name}"
                # Registrar salida por cada producto
                inv_inventory = InventoryService(self.db)
                for item in (invoice.items or []):
                    if item.product_id and item.warehouse_id:
                        movement = StockMovementCreate(
                            warehouse_id=item.warehouse_id,
                            type="OUTPUT",
                            quantity=item.quantity,
                            reason=reason,
                        )
                        await inv_inventory.register_stock_movement(
                            company_id, 
                            movement, 
                            item.product_id,
                            point_emission_id=invoice.point_emission_id
                        )
                # Generar CxC por cuotas (si aplica) al momento de enviar
                try:
                    await self._create_receivables_for_invoice(company_id, invoice)
                except Exception as e:
                    print(f"[WARN] Error creando plan de CxC para factura {invoice.id}: {e}")
                # Mantener estado 'sent'; la firma/autorización se hará async y actualizará access_code/xml_content.
                update_data['status'] = InvoiceStatus.SENT.value
            else:
                # Si ya está sent y aún no tiene xml/access_key, reintentar firma en background
                if invoice.status == InvoiceStatus.SENT and (not getattr(invoice, "xml_content", None) or not getattr(invoice, "access_code", None)):
                    spawn_sign_invoice_task(invoice_id=invoice.id, company_id=company_id, environment=environment)
        if update_data:
            await self.db.execute(
                update(Invoice)
                .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(invoice)
            # Recargar la factura con relaciones para evitar cargas perezosas fuera del contexto async
            invoice = await self.get_invoice_by_id(invoice_id, company_id)

            # Disparar firma en segundo plano SOLO cuando la transición fue draft -> sent
            if previous_status == InvoiceStatus.DRAFT and update_data.get("status") == InvoiceStatus.SENT.value:
                if invoice and invoice.status == InvoiceStatus.SENT:
                    # Evitar repetir si ya está firmado
                    if not getattr(invoice, "xml_content", None) or not getattr(invoice, "access_code", None):
                        spawn_sign_invoice_task(invoice_id=invoice.id, company_id=company_id, environment=environment)
        
        return invoice

    async def _create_receivables_for_invoice(self, company_id: int, invoice: Invoice) -> None:
        """Genera las cuentas por cobrar de una factura al pasar a 'sent' si existe un tipo de crédito.
        - Si NO hay tipo de crédito: no se crea CxC.
        - Si hay tipo de crédito y aplica a ventas:
            * Si cuotas <= 1 → una única CxC por el total.
            * Si cuotas > 1 → divide equitativamente entre el número de cuotas y distribuye fechas hasta due_date.
        """
        # Evitar duplicados: si existen CxC para esta factura, no crear de nuevo
        try:
            by_invoice = await self.db.execute(
                select(AccountReceivable).where(AccountReceivable.company_id == company_id, AccountReceivable.invoice_id == invoice.id)
            )
            if by_invoice.scalars().first():
                return
        except Exception:
            pass
        
        # Si no hay tipo de crédito, no se generan CxC al enviar
        if not getattr(invoice, "credit_type_id", None):
            return

        # Validar tipo de crédito y uso en ventas
        ct = (await self.db.execute(
            select(CreditType).where(CreditType.id == invoice.credit_type_id, CreditType.company_id == company_id)
        )).scalar_one_or_none()
        if not ct or not getattr(ct, "aplica_venta", False):
            return

        rec_service = ReceivablesService(self.db)
        # Determinar número de cuotas (al menos 1)
        num_cuotas = int(ct.cuotas or 1)
        if num_cuotas < 1:
            num_cuas_placeholder = None  # keep parser happy
            num_cuotas = 1

        # Calcular montos por cuota
        from decimal import Decimal, ROUND_HALF_UP
        total = Decimal(str(invoice.total_amount))
        if num_cuotas <= 1:
            await rec_service.create_account_receivable(company_id, AccountReceivableCreate(
                client_id=invoice.client_id,
                invoice_id=invoice.id,
                sales_note_id=None,
                date_issue=invoice.issue_date,
                date_due=invoice.due_date,
                total_amount=total,
                balance=total,
            ))
            return

        base = (total / Decimal(num_cuotas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        amounts = [base for _ in range(num_cuotas)]
        # Ajustar diferencia por redondeo en la última cuota
        diff = total - sum(amounts)
        if diff != Decimal("0.00"):
            amounts[-1] = (amounts[-1] + diff).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Generar fechas mensuales: primera en due_date, luego mismo día en meses sucesivos
        from calendar import monthrange
        from datetime import date as _date

        def add_months_safe(d: _date, months: int) -> _date:
            year = d.year + ((d.month - 1 + months) // 12)
            month = ((d.month - 1 + months) % 12) + 1
            last_day = monthrange(year, month)[1]
            day = d.day if d.day <= last_day else last_day
            return _date(year, month, day)

        for i in range(num_cuotas):
            due = add_months_safe(invoice.due_date, i)
            await rec_service.create_account_receivable(company_id, AccountReceivableCreate(
                client_id=invoice.client_id,
                invoice_id=invoice.id,
                sales_note_id=None,
                date_issue=invoice.issue_date,
                date_due=due,
                total_amount=amounts[i],
                balance=amounts[i],
            ))
    
    async def delete_invoice(self, invoice_id: int, company_id: int) -> bool:
        """Eliminar factura permanentemente y limpiar datos relacionados"""
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        # 1. Revertir movimientos de stock creados por esta factura
        # Construir motivo: FAC {estab}-{pto}-{sec}
        estab = str(invoice.establishment_id).zfill(3)
        pto_emision = "001"
        secuencial = str(invoice.invoice_number)[-9:].zfill(9)
        reason = f"FAC {estab}-{pto_emision}-{secuencial}"
        
        # Buscar movimientos de stock por este motivo y eliminarlos (lo cual restaura el stock)
        inv_service = InventoryService(self.db)
        # Buscar movimientos de tipo OUTPUT con ese motivo
        movements_result = await self.db.execute(
            select(ProductStockMovement).where(
                ProductStockMovement.company_id == company_id,
                ProductStockMovement.note == reason
            )
        )
        movements = movements_result.scalars().all()
        for movement in movements:
            try:
                # Usar delete_stock_movement que ya maneja la reversión del stock
                await inv_service.delete_stock_movement(company_id, movement.id)
            except Exception as e:
                print(f"[WARN] Error revirtiendo stock para factura {invoice.id}: {e}")

        # 2. Eliminar Cuentas por Cobrar
        from app.models.receivables import AccountReceivable
        await self.db.execute(
            delete(AccountReceivable).where(
                AccountReceivable.invoice_id == invoice.id,
                AccountReceivable.company_id == company_id
            )
        )
        
        # 4. Decrementar secuencial en establishment si es la última factura
        if invoice.establishment_id:
            est = (await self.db.execute(
                select(Establishment)
                .where(Establishment.id == invoice.establishment_id, Establishment.company_id == company_id)
                .with_for_update()
            )).scalar_one_or_none()
            
            if est:
                try:
                    # Extraer los últimos 9 dígitos del invoice_number
                    inv_num = str(invoice.invoice_number or "")
                    parts = inv_num.split('-')
                    if len(parts) >= 3:
                        seq_str = parts[-1]
                        if seq_str.isdigit():
                            doc_seq = int(seq_str)
                            current_est_seq = int(getattr(est, "invoice_seq", 0) or 0)
                            
                            if doc_seq == current_est_seq and current_est_seq > 0:
                                est.invoice_seq = current_est_seq - 1
                                self.db.add(est)
                except Exception as e:
                    print(f"[WARN] No se pudo decrementar secuencial de factura en establishment: {e}")

        # 5. Eliminar factura permanentemente
        await self.db.delete(invoice)
        await self.db.commit()
        
        return True
    
    async def cancel_invoice(self, invoice_id: int, company_id: int) -> Invoice:
        """Cancelar factura"""
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        if invoice.status == InvoiceStatus.PAID:
            raise ConflictException("No se puede cancelar una factura pagada")
        
        if invoice.status == InvoiceStatus.CANCELLED:
            raise ConflictException("La factura ya está cancelada")
        
        # Restaurar stock de productos si la factura no está pagada
        if invoice.status != InvoiceStatus.PAID:
            inv_inventory = InventoryService(self.db)
            for item in invoice.items:
                if item.product_id and item.warehouse_id:
                    movement = StockMovementCreate(
                        warehouse_id=item.warehouse_id,
                        type="INPUT",
                        quantity=item.quantity,
                        reason=f"Reverso por cancelación de factura {invoice.invoice_number}",
                    )
                    try:
                        await inv_inventory.register_stock_movement(
                            company_id, 
                            movement, 
                            item.product_id,
                            point_emission_id=invoice.point_emission_id
                        )
                    except Exception:
                        pass
        
        # Cambiar estado a cancelada (persistiendo el valor en minúsculas)
        await self.db.execute(
            update(Invoice)
            .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
            .values(status=InvoiceStatus.CANCELLED.value)
        )
        
        # También cancelar las cuentas por cobrar asociadas
        from app.models.receivables import AccountReceivable, AccountsReceivableStatus
        await self.db.execute(
            update(AccountReceivable)
            .where(
                AccountReceivable.invoice_id == invoice_id
            )
            .values(status=AccountsReceivableStatus.CANCELLED.value)
        )
        
        await self.db.commit()
        # Re-fetch invoice to ensure all relationships are loaded for serialization
        invoice = await self.get_invoice_by_id(invoice_id, company_id)
        
        return invoice
