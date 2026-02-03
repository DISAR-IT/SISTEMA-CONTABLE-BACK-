from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.purchase import Purchase, PurchaseItem, PurchaseStatus
from app.models.supplier import Supplier
from app.models.product import Product, ProductStockMovement
from app.models.service import Service
from app.models.payment_form import PaymentForm
from app.models.credit_type import CreditType
from app.models.establishment import Establishment
from app.models.warehouse import Warehouse
from app.models.accounting import JournalEntry
from app.schemas.purchase import PurchaseCreate, PurchaseUpdate, PurchaseSearch, PurchaseStatusUpdate
from app.schemas.common import PaginationParams
from app.services.accounting_integration import AccountingIntegrationService
from app.services.inventory_service import InventoryService
from app.services.payables_service import PayablesService
from app.schemas.payables import AccountPayableCreate
from app.schemas.stock import StockMovementCreate
from app.models.receivables import AccountReceivable # Just in case but likely not needed for purchases


class PurchaseService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_purchase_by_id(self, purchase_id: int, company_id: int) -> Optional[Purchase]:
        result = await self.db.execute(
            select(Purchase)
            .options(
                selectinload(Purchase.supplier),
                selectinload(Purchase.category),
                selectinload(Purchase.credit_type),
                selectinload(Purchase.payment_form),
                selectinload(Purchase.created_by_user),
                selectinload(Purchase.items).selectinload(PurchaseItem.product),
                selectinload(Purchase.items).selectinload(PurchaseItem.service),
                selectinload(Purchase.items).selectinload(PurchaseItem.warehouse),
                selectinload(Purchase.journal_entry)
            )
            .where(Purchase.id == purchase_id, Purchase.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_purchase_by_number(self, invoice_number: str, supplier_id: int, company_id: int) -> Optional[Purchase]:
        """Obtener factura de compra por número y proveedor en la empresa"""
        result = await self.db.execute(
            select(Purchase).where(
                Purchase.invoice_number == invoice_number, 
                Purchase.supplier_id == supplier_id,
                Purchase.company_id == company_id
            )
        )
        return result.scalar_one_or_none()
    
    async def get_purchases(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[PurchaseSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Purchase], int]:
        query = select(Purchase).options(
            selectinload(Purchase.supplier),
            selectinload(Purchase.category),
            selectinload(Purchase.credit_type),
            selectinload(Purchase.payment_form),
                selectinload(Purchase.created_by_user),
            selectinload(Purchase.items).selectinload(PurchaseItem.product),
            selectinload(Purchase.items).selectinload(PurchaseItem.service),
            selectinload(Purchase.items).selectinload(PurchaseItem.warehouse),
            selectinload(Purchase.journal_entry)
        ).where(Purchase.company_id == company_id)
        
        # En compras, el point_emission_id puede no ser crítico para filtrar salvo que se quiera ver por sucursal
        if point_emission_id:
            query = query.where(Purchase.point_emission_id == point_emission_id)
        
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Purchase.invoice_number.ilike(search_term)) |
                    (Purchase.notes.ilike(search_term))
                )
            if search_params.supplier_id:
                query = query.where(Purchase.supplier_id == search_params.supplier_id)
            if search_params.status:
                query = query.where(Purchase.status == search_params.status)
            if search_params.is_transit is not None:
                query = query.join(Purchase.items).where(PurchaseItem.is_transit == search_params.is_transit).distinct()
            if search_params.issue_date_from:
                query = query.where(Purchase.issue_date >= search_params.issue_date_from)
            if search_params.issue_date_to:
                query = query.where(Purchase.issue_date <= search_params.issue_date_to)
            if search_params.due_date_from:
                query = query.where(Purchase.due_date >= search_params.due_date_from)
            if search_params.due_date_to:
                query = query.where(Purchase.due_date <= search_params.due_date_to)
        
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        purchases = result.scalars().all()
        
        return purchases, total
    
    async def create_purchase(self, purchase_data: PurchaseCreate, company_id: int, user_id: int, establishment_id: int, point_emission_id: Optional[int] = None) -> Purchase:
        # Validar proveedor
        supplier_result = await self.db.execute(
            select(Supplier).where(Supplier.id == purchase_data.supplier_id, Supplier.company_id == company_id)
        )
        supplier = supplier_result.scalar_one_or_none()
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")

        # Verificar unicidad (factura + proveedor)
        existing = await self.get_purchase_by_number(purchase_data.invoice_number, purchase_data.supplier_id, company_id)
        if existing:
            raise ConflictException(f"La factura {purchase_data.invoice_number} de este proveedor ya está registrada")

        # Validar establecimiento de registro
        est_id = purchase_data.establishment_id or establishment_id
        establishment = (await self.db.execute(
            select(Establishment).where(Establishment.id == est_id, Establishment.company_id == company_id)
        )).scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado")

        # Create
        purchase_dict = purchase_data.model_dump(exclude={'items'})
        purchase_dict['company_id'] = company_id
        purchase_dict['created_by_user_id'] = user_id
        purchase_dict['establishment_id'] = est_id
        # point_emission_id might be relevant for where the user is logged in
        purchase_dict['point_emission_id'] = point_emission_id
        
        if 'ice_amount' in purchase_dict and purchase_dict['ice_amount'] is not None:
            purchase_dict['ice_amount'] = str(purchase_dict['ice_amount'])

        purchase = Purchase(**purchase_dict)
        self.db.add(purchase)
        await self.db.flush()

        for item_data in purchase_data.items:
            # Validations
            if item_data.product_id:
               prod = await self.db.scalar(select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id))
               if not prod: raise NotFoundException(f"Producto {item_data.product_id} no encontrado")
            if item_data.service_id:
               srv = await self.db.scalar(select(Service).where(Service.id == item_data.service_id, Service.company_id == company_id))
               if not srv: raise NotFoundException(f"Servicio {item_data.service_id} no encontrado")
            if item_data.warehouse_id:
               wh = await self.db.scalar(select(Warehouse).where(Warehouse.id == item_data.warehouse_id, Warehouse.company_id == company_id))
               if not wh: raise NotFoundException(f"Bodega {item_data.warehouse_id} no encontrada")
            
            # Create Item
            item = PurchaseItem(
                purchase_id=purchase.id,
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
                total_amount=item_data.total_amount,
                is_transit=item_data.is_transit
            )
            self.db.add(item)
            
        await self.db.commit()
        await self.db.refresh(purchase)
        return await self.get_purchase_by_id(purchase.id, company_id)

    async def update_purchase(self, purchase_id: int, purchase_data: PurchaseUpdate, company_id: int) -> Purchase:
        purchase = await self.get_purchase_by_id(purchase_id, company_id)
        if not purchase:
            raise NotFoundException("Compra no encontrada")
        
        if purchase.status != PurchaseStatus.DRAFT:
             raise ConflictException("Solo se pueden editar compras en estado borrador")

        update_data = purchase_data.model_dump(exclude_unset=True)
        
        # Handle Items Update
        if 'items' in update_data:
            items_data = update_data.pop('items')
            existing_items_map = {item.id: item for item in purchase.items}
            
            for item_data in items_data:
                item_id = item_data.get('id')
                if item_id and item_id in existing_items_map:
                    item_model = existing_items_map[item_id]
                    
                    # Validaciones si cambian IDs
                    if item_data.get('product_id'):
                        prod = await self.db.scalar(select(Product).where(Product.id == item_data['product_id'], Product.company_id == company_id))
                        if not prod: raise NotFoundException(f"Producto {item_data['product_id']} no encontrado")
                    
                    if item_data.get('service_id'):
                        srv = await self.db.scalar(select(Service).where(Service.id == item_data['service_id'], Service.company_id == company_id))
                        if not srv: raise NotFoundException(f"Servicio {item_data['service_id']} no encontrado")
                        
                    if item_data.get('warehouse_id'):
                        wh = await self.db.scalar(select(Warehouse).where(Warehouse.id == item_data['warehouse_id'], Warehouse.company_id == company_id))
                        if not wh: raise NotFoundException(f"Bodega {item_data['warehouse_id']} no encontrada")

                    # Update fields
                    for field, value in item_data.items():
                        if field != 'id' and value is not None:
                            setattr(item_model, field, value)
                    self.db.add(item_model)
        
        if 'status' in update_data: # Status update handled separately
             del update_data['status']
             
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])

        if update_data:
            await self.db.execute(
                update(Purchase)
                .where(Purchase.id == purchase_id, Purchase.company_id == company_id)
                .values(**update_data)
            )
            
        await self.db.commit()
            
        return await self.get_purchase_by_id(purchase_id, company_id)

    async def update_purchase_status(self, purchase_id: int, status_data: PurchaseStatusUpdate, company_id: int) -> Purchase:
        purchase = await self.get_purchase_by_id(purchase_id, company_id)
        if not purchase:
            raise NotFoundException("Compra no encontrada")
            
        new_status = status_data.status
        if isinstance(new_status, PurchaseStatus):
            new_status = new_status.value
        
        # TRANSITIONS
        # DRAFT -> COMPLETED
        if purchase.status == PurchaseStatus.DRAFT and new_status == PurchaseStatus.COMPLETED.value:
            # 1. Update Stock (Increase)
            inv_service = InventoryService(self.db)
            reason = f"Compra Factura {purchase.invoice_number} Proveedor {purchase.supplier.full_name}"
            for item in (purchase.items or []):
                if item.product_id and item.warehouse_id:
                    movement = StockMovementCreate(
                        warehouse_id=item.warehouse_id,
                        type="INPUT",
                        quantity=item.quantity,
                        reason=reason
                    )
                    await inv_service.register_stock_movement(
                         company_id=company_id,
                         data=movement,
                         product_id=item.product_id,
                         point_emission_id=purchase.point_emission_id
                    )
            
            # 2. Create Accounts Payable (if credit)
            await self._create_payables_for_purchase(company_id, purchase)

            # 3. Create Journal Entry
            acc_service = AccountingIntegrationService(self.db)
            try:
                # Need to implement create_journal_from_purchase in acc_service first!
                if hasattr(acc_service, 'create_journal_from_purchase'):
                    await acc_service.create_journal_from_purchase(purchase_id, company_id, purchase.created_by_user_id)
            except Exception as e:
                print(f"Error creating journal for purchase {purchase_id}: {e}")

            purchase.status = PurchaseStatus.COMPLETED
            if status_data.payment_date:
                purchase.payment_date = status_data.payment_date
            
            self.db.add(purchase)
            await self.db.commit()

        # COMPLETED -> CANCELLED
        elif purchase.status == PurchaseStatus.COMPLETED and new_status == PurchaseStatus.CANCELLED.value:
            # Reverse everything
             # 1. Reverse Stock (OUTPUT)
            inv_service = InventoryService(self.db)
            reason = f"Reverso Compra {purchase.invoice_number}"
            for item in (purchase.items or []):
                 if item.product_id and item.warehouse_id:
                    movement = StockMovementCreate(
                        warehouse_id=item.warehouse_id,
                        type="OUTPUT",
                        quantity=item.quantity,
                        reason=reason
                    )
                    await inv_service.register_stock_movement(
                         company_id=company_id,
                         data=movement,
                         product_id=item.product_id,
                         point_emission_id=purchase.point_emission_id
                    )
            
            # 2. Cancel Accounts Payable
            from app.models.payables import AccountPayable, AccountsPayableStatus
            await self.db.execute(
                update(AccountPayable)
                .where(AccountPayable.purchase_id == purchase.id, AccountPayable.company_id == company_id)
                .values(status=AccountsPayableStatus.CANCELLED)
            )
            
            # 3. Reverse Accounting
            # Delete or reverse journal
            if purchase.journal_id:
                # Reverse logic or just delete if allowed
                pass

            purchase.status = PurchaseStatus.CANCELLED
            self.db.add(purchase)
            await self.db.commit()
            
        return await self.get_purchase_by_id(purchase_id, company_id)

    async def delete_purchase(self, purchase_id: int, company_id: int) -> bool:
        purchase = await self.get_purchase_by_id(purchase_id, company_id)
        if not purchase:
            raise NotFoundException("Compra no encontrada")
        
        if purchase.status != PurchaseStatus.DRAFT:
            raise ConflictException("No se puede eliminar una compra procesada. Debe cancelarla primero.")
            
        await self.db.delete(purchase)
        await self.db.commit()
        return True

    async def _create_payables_for_purchase(self, company_id: int, purchase: Purchase) -> None:
        """Genera las cuentas por pagar de una compra al pasar a COMPLETED si existe un tipo de crédito.
        - Si NO hay tipo de crédito: no se crea CxP.
        - Si hay tipo de crédito y aplica a compras:
            * Si cuotas <= 1 → una única CxP por el total.
            * Si cuotas > 1 → divide equitativamente entre el número de cuotas y distribuye fechas.
        """
        # Evitar duplicados
        from app.models.payables import AccountPayable
        exists = await self.db.scalar(
            select(AccountPayable).where(AccountPayable.purchase_id == purchase.id, AccountPayable.company_id == company_id)
        )
        if exists:
            return

        pay_service = PayablesService(self.db)
        num_cuotas = 1
        if purchase.credit_type_id:
            ct = await self.db.scalar(select(CreditType).where(CreditType.id == purchase.credit_type_id, CreditType.company_id == company_id))
            if ct:
                num_cuotas = int(ct.cuotas or 1)

        if num_cuotas < 1:
            num_cuotas = 1

        # Calcular montos por cuota
        from decimal import Decimal, ROUND_HALF_UP
        total = Decimal(str(purchase.total_amount))
        
        if num_cuotas <= 1:
            await pay_service.create_account_payable(company_id, AccountPayableCreate(
                supplier_id=purchase.supplier_id,
                purchase_id=purchase.id,
                date_issue=purchase.issue_date,
                date_due=purchase.due_date,
                total_amount=total,
                balance=total,
            ), point_emission_id=purchase.point_emission_id)
            return

        base = (total / Decimal(num_cuotas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        amounts = [base for _ in range(num_cuotas)]
        # Ajustar diferencia por redondeo en la última cuota
        diff = total - sum(amounts)
        if diff != Decimal("0.00"):
            amounts[-1] = (amounts[-1] + diff).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Generar fechas mensuales: primera en due_date (o issue_date + 1 mes?), 
        # siguiendo patrón invoice_service: "Primera en due_date, luego monthly"
        from calendar import monthrange
        from datetime import date as _date

        def add_months_safe(d: _date, months: int) -> _date:
            year = d.year + ((d.month - 1 + months) // 12)
            month = ((d.month - 1 + months) % 12) + 1
            last_day = monthrange(year, month)[1]
            day = d.day if d.day <= last_day else last_day
            return _date(year, month, day)

        # Start date logic: Si due_date es diferente a issue_date, usamos due_date como primera fecha?
        # InvoiceService usa invoice.due_date como base para la *primera* y suma meses.
        # Asumimos que el usuario puso la fecha de vencimiento de la primera cuota en `due_date`.
        start_date = purchase.due_date

        for i in range(num_cuotas):
            due = add_months_safe(start_date, i)
            await pay_service.create_account_payable(company_id, AccountPayableCreate(
                supplier_id=purchase.supplier_id,
                purchase_id=purchase.id,
                date_issue=purchase.issue_date,
                date_due=due,
                total_amount=amounts[i],
                balance=amounts[i],
            ), point_emission_id=purchase.point_emission_id)
