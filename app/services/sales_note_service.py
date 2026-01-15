from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.sales_note import SalesNote, SalesNoteItem, SalesNoteStatus
from app.models.client import Client
from app.models.seller import Seller
from app.models.product import Product
from app.models.service import Service
from app.models.payment_form import PaymentForm
from app.models.credit_type import CreditType
from app.models.establishment import Establishment
from app.models.warehouse import Warehouse
from app.models.receivables import AccountReceivable
from app.schemas.sales_note import SalesNoteCreate, SalesNoteUpdate, SalesNoteSearch, SalesNoteStatusUpdate
from app.schemas.common import PaginationParams
from app.services.accounting_integration import AccountingIntegrationService
from app.services.receivables_service import ReceivablesService
from app.schemas.receivables import AccountReceivableCreate
from app.services.inventory_service import InventoryService
from app.schemas.stock import StockMovementCreate


class SalesNoteService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def _get_next_sales_note_number(self, company_id: int, establishment_id: int) -> str:
        """Obtener el siguiente número secuencial formateado por serie.
        Formato: EEE-PPP-SSSSSSSSS
        - EEE: establecimiento con 3 dígitos (zfill)
        - PPP: punto de emisión (por ahora fijo '001')
        - SSSSSSSSS: secuencial de 9 dígitos
        El secuencial se incrementa en base a la última nota de venta de la empresa y del establecimiento.
        """
        result = await self.db.execute(
            select(SalesNote)
            .where(
                SalesNote.company_id == company_id,
                SalesNote.establishment_id == establishment_id
            )
            .order_by(SalesNote.created_at.desc())
            .limit(1)
        )
        last_sales_note = result.scalar_one_or_none()
        estab_code = str(establishment_id).zfill(3)
        pto_emision = "001"
        if not last_sales_note or not getattr(last_sales_note, "sales_note_number", None):
            next_seq = "000000001"
            return f"{estab_code}-{pto_emision}-{next_seq}"
        try:
            last_num_str = str(last_sales_note.sales_note_number)
            # Tomar los últimos 9 dígitos del sales_note_number (ignorando separadores)
            digits = "".join(ch for ch in last_num_str if ch.isdigit())
            last_seq = int(digits[-9:]) if digits else 0
            next_seq = str(last_seq + 1).zfill(9)
            return f"{estab_code}-{pto_emision}-{next_seq}"
        except Exception:
            # Si no se puede parsear, reiniciar secuencia
            return f"{estab_code}-{pto_emision}-000000001"
    
    async def get_sales_note_by_id(self, sales_note_id: int, company_id: int) -> Optional[SalesNote]:
        """Obtener nota de venta por ID y empresa"""
        result = await self.db.execute(
            select(SalesNote)
            .options(
                selectinload(SalesNote.client),
                selectinload(SalesNote.seller),
                selectinload(SalesNote.category),
                selectinload(SalesNote.credit_type),
                selectinload(SalesNote.payment_form),
                selectinload(SalesNote.created_by_user),
                selectinload(SalesNote.items).selectinload(SalesNoteItem.product),
                selectinload(SalesNote.items).selectinload(SalesNoteItem.service)
            )
            .where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_sales_note_by_number(self, sales_note_number: str, company_id: int) -> Optional[SalesNote]:
        """Obtener nota de venta por número y empresa"""
        result = await self.db.execute(
            select(SalesNote).where(SalesNote.sales_note_number == sales_note_number, SalesNote.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_sales_notes(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[SalesNoteSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[SalesNote], int]:
        """Obtener lista de notas de venta con paginación filtradas por empresa"""
        query = select(SalesNote).options(
            selectinload(SalesNote.client),
            selectinload(SalesNote.seller),
            selectinload(SalesNote.category),
            selectinload(SalesNote.credit_type),
            selectinload(SalesNote.payment_form),
            selectinload(SalesNote.created_by_user),
            selectinload(SalesNote.items).selectinload(SalesNoteItem.product),
            selectinload(SalesNote.items).selectinload(SalesNoteItem.service)
        ).where(SalesNote.company_id == company_id, SalesNote.deleted_at.is_(None))
        
        if point_emission_id:
            query = query.where(SalesNote.point_emission_id == point_emission_id)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (SalesNote.sales_note_number.ilike(search_term)) |
                    (SalesNote.notes.ilike(search_term))
                )
            if search_params.client_id:
                query = query.where(SalesNote.client_id == search_params.client_id)
            if search_params.status:
                query = query.where(SalesNote.status == search_params.status)
            if search_params.issue_date_from:
                query = query.where(SalesNote.issue_date >= search_params.issue_date_from)
            if search_params.issue_date_to:
                query = query.where(SalesNote.issue_date <= search_params.issue_date_to)
            if search_params.due_date_from:
                query = query.where(SalesNote.due_date >= search_params.due_date_from)
            if search_params.due_date_to:
                query = query.where(SalesNote.due_date <= search_params.due_date_to)
            if search_params.is_paid is not None:
                if search_params.is_paid:
                    query = query.where(SalesNote.status == SalesNoteStatus.PAID)
                else:
                    query = query.where(SalesNote.status != SalesNoteStatus.PAID)
            if search_params.is_overdue is not None:
                if search_params.is_overdue:
                    query = query.where(
                        SalesNote.status.notin_([SalesNoteStatus.PAID, SalesNoteStatus.CANCELLED]),
                        SalesNote.due_date < date.today()
                    )
                else:
                    query = query.where(
                        (SalesNote.status.in_([SalesNoteStatus.PAID, SalesNoteStatus.CANCELLED])) |
                        (SalesNote.due_date >= date.today())
                    )
        
        # Contar total
        count_query = select(func.count(SalesNote.id)).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.order_by(SalesNote.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        sales_notes = result.scalars().all()
        
        return sales_notes, total
    
    async def create_sales_note(self, sales_note_data: SalesNoteCreate, company_id: int, user_id: int, establishment_id: int, point_emission_id: Optional[int] = None) -> SalesNote:
        """Crear nueva nota de venta"""
        # Verificar número único si se proporciona
        if sales_note_data.sales_note_number:
            existing = await self.get_sales_note_by_number(sales_note_data.sales_note_number, company_id)
            if existing:
                raise ConflictException("El número de nota de venta ya está registrado en esta empresa")
        
        # Verificar que el cliente pertenezca a la empresa
        client_result = await self.db.execute(
            select(Client).where(Client.id == sales_note_data.client_id, Client.company_id == company_id)
        )
        client = client_result.scalar_one_or_none()
        if not client:
            raise NotFoundException("Cliente no encontrado")
        
        # Verificar que el vendedor pertenezca a la empresa (si se envía)
        if getattr(sales_note_data, "seller_id", None) is not None:
            seller_result = await self.db.execute(
                select(Seller).where(Seller.id == sales_note_data.seller_id, Seller.company_id == company_id)
            )
            seller = seller_result.scalar_one_or_none()
            if not seller:
                raise NotFoundException("Vendedor no encontrado")
        
        # Validar establecimiento desde contexto
        est_result = await self.db.execute(
            select(Establishment).where(
                Establishment.id == establishment_id,
                Establishment.company_id == company_id
            )
        )
        establishment = est_result.scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")

        # Validar forma de pago si se envía
        if getattr(sales_note_data, "payment_form_id", None) is not None:
            pf = (await self.db.execute(
                select(PaymentForm).where(PaymentForm.id == sales_note_data.payment_form_id, PaymentForm.company_id == company_id)
            )).scalar_one_or_none()
            if not pf:
                raise NotFoundException("Forma de pago no encontrada")
        
        # Validar tipo de crédito si se envía
        if getattr(sales_note_data, "credit_type_id", None) is not None:
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == sales_note_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")
        
        # Determinar número de nota de venta (formato serie: EEE-001-SSSSSSSSS)
        sales_note_number_to_use = sales_note_data.sales_note_number or await self._get_next_sales_note_number(company_id, establishment_id)

        # Crear nota de venta
        sales_note_dict = sales_note_data.model_dump(exclude={'items', 'establishment_id'})
        sales_note_dict['sales_note_number'] = sales_note_number_to_use
        sales_note_dict['company_id'] = company_id
        sales_note_dict['created_by_user_id'] = user_id
        sales_note_dict['establishment_id'] = establishment_id
        sales_note_dict['point_emission_id'] = point_emission_id
        # Generar due_date automáticamente si no se proporciona (usar la misma fecha de emisión)
        if 'due_date' not in sales_note_dict or sales_note_dict.get('due_date') is None:
            sales_note_dict['due_date'] = sales_note_dict.get('issue_date')
        # NOTA: NO se genera access_code para notas de venta
        
        # Convertir ice_amount a string si es necesario
        if 'ice_amount' in sales_note_dict and sales_note_dict['ice_amount'] is not None:
            sales_note_dict['ice_amount'] = str(sales_note_dict['ice_amount'])
        
        # Crear la nota de venta con los totales enviados desde el frontend
        sales_note = SalesNote(**sales_note_dict)
        self.db.add(sales_note)
        await self.db.flush()
        
        # Crear items con los totales enviados desde el frontend (sin afectar stock aún)
        for item_data in sales_note_data.items:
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
            item = SalesNoteItem(
                sales_note_id=sales_note.id,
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
        await self.db.refresh(sales_note)

        # Generar asiento contable automático para la venta
        try:
            integration = AccountingIntegrationService(self.db)
            await integration.create_journal_from_sales_note(sales_note.id, company_id, user_id)
        except Exception as e:
            # No bloquear la creación de nota de venta si falla contabilidad; se puede reintentar
            print(f"[WARN] Error generando asiento contable para nota de venta {sales_note.id}: {e}")

        # Nota: la CxC se generará cuando la nota de venta pase a estado 'sent' (no al crear)

        # Obtener la nota de venta creada con sus relaciones
        created_sales_note = await self.get_sales_note_by_id(sales_note.id, company_id)
        return created_sales_note
    
    async def update_sales_note(self, sales_note_id: int, sales_note_data: SalesNoteUpdate, company_id: int) -> SalesNote:
        """Actualizar nota de venta"""
        sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        
        # Verificar número único si se está actualizando
        if sales_note_data.sales_note_number and sales_note_data.sales_note_number != sales_note.sales_note_number:
            existing = await self.get_sales_note_by_number(sales_note_data.sales_note_number, company_id)
            if existing:
                raise ConflictException("El número de nota de venta ya está registrado en esta empresa")
        
        # Verificar que el cliente pertenezca a la empresa si se está actualizando
        if sales_note_data.client_id and sales_note_data.client_id != sales_note.client_id:
            client_result = await self.db.execute(
                select(Client).where(Client.id == sales_note_data.client_id, Client.company_id == company_id)
            )
            client = client_result.scalar_one_or_none()
            if not client:
                raise NotFoundException("Cliente no encontrado")
        
        # Verificar que el vendedor pertenezca a la empresa si se está actualizando
        if sales_note_data.seller_id and sales_note_data.seller_id != getattr(sales_note, "seller_id", None):
            seller_result = await self.db.execute(
                select(Seller).where(Seller.id == sales_note_data.seller_id, Seller.company_id == company_id)
            )
            seller = seller_result.scalar_one_or_none()
            if not seller:
                raise NotFoundException("Vendedor no encontrado")
        
        # Validar tipo de crédito si se envía
        if getattr(sales_note_data, "credit_type_id", None) is not None and sales_note_data.credit_type_id != getattr(sales_note, "credit_type_id", None):
            ct = (await self.db.execute(
                select(CreditType).where(CreditType.id == sales_note_data.credit_type_id, CreditType.company_id == company_id)
            )).scalar_one_or_none()
            if not ct:
                raise NotFoundException("Tipo de crédito no encontrado")
        
        # Actualizar campos
        update_data = sales_note_data.model_dump(exclude_unset=True, exclude={'items'})
        
        # Asegurar que el enum de estado se persista como su valor (minúsculas)
        if 'status' in update_data and isinstance(update_data['status'], SalesNoteStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()

        # Convertir ice_amount a string si es necesario
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
        
        # Actualizar items si se proporcionan
        if 'items' in sales_note_data.model_dump(exclude_unset=True) and sales_note_data.items is not None:
            # Eliminar items existentes
            await self.db.execute(
                delete(SalesNoteItem).where(SalesNoteItem.sales_note_id == sales_note_id)
            )
            await self.db.flush()
            
            # Crear nuevos items
            for item_data in sales_note_data.items:
                # Verificar producto o servicio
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
                
                item = SalesNoteItem(
                    sales_note_id=sales_note_id,
                    product_id=item_data.product_id,
                    service_id=item_data.service_id,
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
        
        if update_data:
            await self.db.execute(
                update(SalesNote)
                .where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(sales_note)
            # Recargar la nota de venta con relaciones para evitar lazy loads fuera del contexto async
            sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        
        return sales_note
    
    async def update_sales_note_status(self, sales_note_id: int, status_data: SalesNoteStatusUpdate, company_id: int) -> SalesNote:
        """Actualizar estado de la nota de venta"""
        sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        
        # Validar transiciones de estado
        if sales_note.status == SalesNoteStatus.PAID and status_data.status != SalesNoteStatus.PAID:
            raise ConflictException("No se puede cambiar el estado de una nota de venta pagada")
        
        if sales_note.status == SalesNoteStatus.CANCELLED and status_data.status != SalesNoteStatus.CANCELLED:
            raise ConflictException("No se puede cambiar el estado de una nota de venta cancelada")
        
        # Actualizar estado
        update_data = status_data.model_dump(exclude_unset=True)
        if 'status' in update_data and isinstance(update_data['status'], SalesNoteStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()
        
        # Si cambia a 'sent', registrar salidas de stock y luego generar receivables y promover a 'authorized'
        # NOTA: NO se genera access_code para notas de venta
        if update_data.get('status') == SalesNoteStatus.SENT.value:
            if sales_note.status == SalesNoteStatus.DRAFT:
                # Construir motivo: NV {estab}-{pto}-{sec} Cliente: {nombre} Vendedor: {nombre}
                estab = str(sales_note.establishment_id).zfill(3)
                pto_emision = "001"
                secuencial = str(sales_note.sales_note_number)[-9:].zfill(9)
                
                client_name = sales_note.client.display_name if sales_note.client else ""
                seller_name = sales_note.seller.full_name if sales_note.seller else ""
                reason = f"NV {estab}-{pto_emision}-{secuencial} Cliente: {client_name} Vendedor: {seller_name}"
                # Registrar salida por cada producto
                inv_inventory = InventoryService(self.db)
                for item in (sales_note.items or []):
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
                            point_emission_id=sales_note.point_emission_id
                        )
                # Generar CxC por cuotas (si aplica) al momento de enviar
                try:
                    await self._create_receivables_for_sales_note(company_id, sales_note)
                except Exception as e:
                    print(f"[WARN] Error creando plan de CxC para nota de venta {sales_note.id}: {e}")
                # Promover a authorized (sin generar access_code)
                update_data['status'] = SalesNoteStatus.AUTHORIZED.value
            else:
                # Evitar doble salida de stock; pero asegurar que se creen receivables si no existen
                try:
                    await self._create_receivables_for_sales_note(company_id, sales_note)
                except Exception as e:
                    print(f"[WARN] Error creando plan de CxC para nota de venta {sales_note.id}: {e}")
                # Promover a authorized
                update_data['status'] = SalesNoteStatus.AUTHORIZED.value
        
        if update_data:
            await self.db.execute(
                update(SalesNote)
                .where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(sales_note)
            # Recargar la nota de venta con relaciones para evitar cargas perezosas fuera del contexto async
            sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        
        return sales_note

    async def _create_receivables_for_sales_note(self, company_id: int, sales_note: SalesNote) -> None:
        """Genera las cuentas por cobrar de una nota de venta al pasar a 'sent' si existe un tipo de crédito.
        - Si NO hay tipo de crédito: no se crea CxC.
        - Si hay tipo de crédito y aplica a ventas:
            * Si cuotas <= 1 → una única CxC por el total.
            * Si cuotas > 1 → divide equitativamente entre el número de cuotas y distribuye fechas hasta due_date.
        """
        # Evitar duplicados: si existen CxC para esta nota de venta, no crear de nuevo
        try:
            by_sales_note = await self.db.execute(
                select(AccountReceivable).where(AccountReceivable.company_id == company_id, AccountReceivable.sales_note_id == sales_note.id)
            )
            if by_sales_note.scalars().first():
                return
        except Exception:
            pass
        
        # Si no hay tipo de crédito, no se generan CxC al enviar
        if not getattr(sales_note, "credit_type_id", None):
            return

        # Validar tipo de crédito y uso en ventas
        ct = (await self.db.execute(
            select(CreditType).where(CreditType.id == sales_note.credit_type_id, CreditType.company_id == company_id)
        )).scalar_one_or_none()
        if not ct or not getattr(ct, "aplica_venta", False):
            return

        rec_service = ReceivablesService(self.db)
        # Determinar número de cuotas (al menos 1)
        num_cuotas = int(ct.cuotas or 1)
        if num_cuotas < 1:
            num_cuotas = 1

        # Calcular montos por cuota
        from decimal import Decimal, ROUND_HALF_UP
        total = Decimal(str(sales_note.total_amount))
        if num_cuotas <= 1:
            await rec_service.create_account_receivable(
                company_id, 
                AccountReceivableCreate(
                    client_id=sales_note.client_id,
                    invoice_id=None,
                    sales_note_id=sales_note.id,
                    date_issue=sales_note.issue_date,
                    date_due=sales_note.due_date,
                    total_amount=total,
                    balance=total,
                ),
                point_emission_id=sales_note.point_emission_id
            )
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
            due = add_months_safe(sales_note.due_date, i)
            await rec_service.create_account_receivable(
                company_id, 
                AccountReceivableCreate(
                    client_id=sales_note.client_id,
                    invoice_id=None,
                    sales_note_id=sales_note.id,
                    date_issue=sales_note.issue_date,
                    date_due=due,
                    total_amount=amounts[i],
                    balance=amounts[i],
                ),
                point_emission_id=sales_note.point_emission_id
            )
    
    async def delete_sales_note(self, sales_note_id: int, company_id: int) -> bool:
        """Eliminar nota de venta permanentemente y limpiar datos relacionados"""
        sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        
        # 1. Revertir movimientos de stock creados por esta nota de venta
        # Construir motivo: NV {estab}-{pto}-{sec} Cliente: {nombre} Vendedor: {nombre}
        estab = str(sales_note.establishment_id).zfill(3)
        pto_emision = "001"
        secuencial = str(sales_note.sales_note_number)[-9:].zfill(9)
        
        client_name = sales_note.client.display_name if sales_note.client else ""
        seller_name = sales_note.seller.full_name if sales_note.seller else ""
        reason = f"NV {estab}-{pto_emision}-{secuencial} Cliente: {client_name} Vendedor: {seller_name}"
        
        # Buscar movimientos de stock por este motivo y eliminarlos (lo cual restaura el stock)
        inv_service = InventoryService(self.db)
        # Buscar movimientos de tipo OUTPUT con ese motivo
        from app.models.product import ProductStockMovement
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
                print(f"[WARN] Error revirtiendo stock para nota de venta {sales_note.id}: {e}")

        # 2. Eliminar Cuentas por Cobrar
        await self.db.execute(
            delete(AccountReceivable).where(
                AccountReceivable.sales_note_id == sales_note.id,
                AccountReceivable.company_id == company_id
            )
        )
        
        # 3. Eliminar Asiento Contable si existe
        from app.models.accounting import JournalEntry
        if getattr(sales_note, "journal_id", None):
            await self.db.execute(
                delete(JournalEntry).where(
                    JournalEntry.id == sales_note.journal_id,
                    JournalEntry.company_id == company_id
                )
            )

        # 4. Eliminar nota de venta permanentemente
        await self.db.delete(sales_note)
        await self.db.commit()
        
        return True
    
    async def cancel_sales_note(self, sales_note_id: int, company_id: int) -> SalesNote:
        """Cancelar nota de venta"""
        sales_note = await self.get_sales_note_by_id(sales_note_id, company_id)
        if not sales_note:
            raise NotFoundException("Nota de venta no encontrada")
        
        if sales_note.status == SalesNoteStatus.PAID:
            raise ConflictException("No se puede cancelar una nota de venta pagada")
        
        if sales_note.status == SalesNoteStatus.CANCELLED:
            raise ConflictException("La nota de venta ya está cancelada")
        
        # Restaurar stock de productos si la nota de venta no está pagada
        if sales_note.status != SalesNoteStatus.PAID:
            inv_inventory = InventoryService(self.db)
            for item in sales_note.items:
                if item.product_id and item.warehouse_id:
                    movement = StockMovementCreate(
                        warehouse_id=item.warehouse_id,
                        type="INPUT",
                        quantity=item.quantity,
                        reason=f"Reverso por cancelación de nota de venta {sales_note.sales_note_number}",
                    )
                    try:
                        await inv_inventory.register_stock_movement(
                            company_id, 
                            movement, 
                            item.product_id,
                            point_emission_id=sales_note.point_emission_id
                        )
                    except Exception:
                        pass
        
        # Cambiar estado a cancelada (persistiendo el valor en minúsculas)
        await self.db.execute(
            update(SalesNote)
            .where(SalesNote.id == sales_note_id, SalesNote.company_id == company_id)
            .values(status=SalesNoteStatus.CANCELLED.value)
        )
        await self.db.commit()
        await self.db.refresh(sales_note)
        
        return sales_note
