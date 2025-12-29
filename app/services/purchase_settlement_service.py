from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from datetime import date
import secrets

from app.core.exceptions import NotFoundException, ConflictException
from app.models.purchase_settlement import PurchaseSettlement, PurchaseSettlementItem
from app.models.supplier import Supplier
from app.models.product import Product
from app.models.service import Service
from app.models.establishment import Establishment
from app.models.invoice import InvoiceStatus
from app.schemas.purchase_settlement import (
    PurchaseSettlementCreate, PurchaseSettlementUpdate, PurchaseSettlementSearch,
    PurchaseSettlementStatusUpdate, PurchaseSettlementAuthorizationUpdate
)
from app.schemas.common import PaginationParams
from app.services.payables_service import PayablesService
from app.schemas.payables import AccountPayableCreate


class PurchaseSettlementService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_purchase_settlement_by_id(self, settlement_id: int, company_id: int) -> Optional[PurchaseSettlement]:
        result = await self.db.execute(
            select(PurchaseSettlement)
            .options(
                selectinload(PurchaseSettlement.supplier),
                selectinload(PurchaseSettlement.created_by_user),
                selectinload(PurchaseSettlement.items).selectinload(PurchaseSettlementItem.product),
                selectinload(PurchaseSettlement.items).selectinload(PurchaseSettlementItem.service)
            )
            .where(PurchaseSettlement.id == settlement_id, PurchaseSettlement.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_purchase_settlement_by_number(self, invoice_number: str, company_id: int) -> Optional[PurchaseSettlement]:
        result = await self.db.execute(
            select(PurchaseSettlement).where(PurchaseSettlement.invoice_number == invoice_number, PurchaseSettlement.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_purchase_settlements(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[PurchaseSettlementSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[PurchaseSettlement], int]:
        query = select(PurchaseSettlement).options(
            selectinload(PurchaseSettlement.supplier),
            selectinload(PurchaseSettlement.created_by_user),
            selectinload(PurchaseSettlement.items).selectinload(PurchaseSettlementItem.product),
            selectinload(PurchaseSettlement.items).selectinload(PurchaseSettlementItem.service)
        ).where(PurchaseSettlement.company_id == company_id)

        if point_emission_id:
            query = query.where(PurchaseSettlement.point_emission_id == point_emission_id)
        
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (PurchaseSettlement.invoice_number.ilike(search_term)) |
                    (PurchaseSettlement.notes.ilike(search_term))
                )
            if search_params.supplier_id:
                query = query.where(PurchaseSettlement.supplier_id == search_params.supplier_id)
            if search_params.status:
                query = query.where(PurchaseSettlement.status == search_params.status)
            if search_params.issue_date_from:
                query = query.where(PurchaseSettlement.issue_date >= search_params.issue_date_from)
            if search_params.issue_date_to:
                query = query.where(PurchaseSettlement.issue_date <= search_params.issue_date_to)
            if search_params.due_date_from:
                query = query.where(PurchaseSettlement.due_date >= search_params.due_date_from)
            if search_params.due_date_to:
                query = query.where(PurchaseSettlement.due_date <= search_params.due_date_to)
            if search_params.is_paid is not None:
                if search_params.is_paid:
                    query = query.where(PurchaseSettlement.status == InvoiceStatus.PAID)
                else:
                    query = query.where(PurchaseSettlement.status != InvoiceStatus.PAID)
            if search_params.is_overdue is not None:
                if search_params.is_overdue:
                    query = query.where(
                        PurchaseSettlement.status.notin_([InvoiceStatus.PAID, InvoiceStatus.CANCELLED]),
                        PurchaseSettlement.due_date < date.today()
                    )
                else:
                    query = query.where(
                        (PurchaseSettlement.status.in_([InvoiceStatus.PAID, InvoiceStatus.CANCELLED])) |
                        (PurchaseSettlement.due_date >= date.today())
                    )
        
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        result = await self.db.execute(query)
        settlements = result.scalars().all()
        return settlements, total
    
    async def create_purchase_settlement(self, data: PurchaseSettlementCreate, company_id: int, user_id: int, point_emission_id: Optional[int] = None) -> PurchaseSettlement:
        existing = await self.get_purchase_settlement_by_number(data.invoice_number, company_id)
        if existing:
            raise ConflictException("El número de liquidación ya está registrado en esta empresa")
        
        supplier_result = await self.db.execute(
            select(Supplier).where(Supplier.id == data.supplier_id, Supplier.company_id == company_id)
        )
        supplier = supplier_result.scalar_one_or_none()
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        
        if data.establishment_id is not None:
            est_result = await self.db.execute(
                select(Establishment).where(
                    Establishment.id == data.establishment_id,
                    Establishment.company_id == company_id
                )
            )
            establishment = est_result.scalar_one_or_none()
            if not establishment:
                raise NotFoundException("Establecimiento no encontrado para esta empresa")
        
        settlement_dict = data.model_dump(exclude={'items'})
        settlement_dict['company_id'] = company_id
        settlement_dict['created_by_user_id'] = user_id
        settlement_dict['point_emission_id'] = point_emission_id
        settlement_dict['access_code'] = ''.join(secrets.choice('0123456789') for _ in range(49))
        if 'ice_amount' in settlement_dict and settlement_dict['ice_amount'] is not None:
            settlement_dict['ice_amount'] = str(settlement_dict['ice_amount'])
        
        settlement = PurchaseSettlement(**settlement_dict)
        self.db.add(settlement)
        await self.db.flush()
        
        for item_data in data.items:
            if item_data.product_id:
                product_result = await self.db.execute(
                    select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id)
                )
                product = product_result.scalar_one_or_none()
                if not product:
                    raise NotFoundException(f"Producto con ID {item_data.product_id} no encontrado")
                
                quantity_received = int(item_data.quantity)
                product.stock_quantity += quantity_received
            
            if item_data.service_id:
                service_result = await self.db.execute(
                    select(Service).where(Service.id == item_data.service_id, Service.company_id == company_id)
                )
                service = service_result.scalar_one_or_none()
                if not service:
                    raise NotFoundException(f"Servicio con ID {item_data.service_id} no encontrado")
            
            item = PurchaseSettlementItem(
                purchase_settlement_id=settlement.id,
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
        
        await self.db.commit()
        created = await self.get_purchase_settlement_by_id(settlement.id, company_id)

        # Crear CxP automáticamente
        try:
            pay_service = PayablesService(self.db)
            await pay_service.create_account_payable(company_id, AccountPayableCreate(
                supplier_id=settlement.supplier_id,
                purchase_settlement_id=settlement.id,
                date_issue=settlement.issue_date,
                date_due=settlement.due_date,
                total_amount=settlement.total_amount,
                balance=settlement.total_amount,
            ))
        except Exception as e:
            print(f"[WARN] Error creando CxP para liquidación {settlement.id}: {e}")
        return created
    
    async def update_purchase_settlement(self, settlement_id: int, data: PurchaseSettlementUpdate, company_id: int) -> PurchaseSettlement:
        settlement = await self.get_purchase_settlement_by_id(settlement_id, company_id)
        if not settlement:
            raise NotFoundException("Liquidación no encontrada")
        
        if data.invoice_number and data.invoice_number != settlement.invoice_number:
            existing = await self.get_purchase_settlement_by_number(data.invoice_number, company_id)
            if existing:
                raise ConflictException("El número de liquidación ya está registrado en esta empresa")
        
        if data.supplier_id and data.supplier_id != settlement.supplier_id:
            supplier_result = await self.db.execute(
                select(Supplier).where(Supplier.id == data.supplier_id, Supplier.company_id == company_id)
            )
            supplier = supplier_result.scalar_one_or_none()
            if not supplier:
                raise NotFoundException("Proveedor no encontrado")
        
        update_data = data.model_dump(exclude_unset=True)
        if 'status' in update_data and isinstance(update_data['status'], InvoiceStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()
        if 'ice_amount' in update_data and update_data['ice_amount'] is not None:
            update_data['ice_amount'] = str(update_data['ice_amount'])
        
        if update_data:
            await self.db.execute(
                update(PurchaseSettlement)
                .where(PurchaseSettlement.id == settlement_id, PurchaseSettlement.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(settlement)
        return settlement
    
    async def update_purchase_settlement_authorization(self, settlement_id: int, company_id: int, data: PurchaseSettlementAuthorizationUpdate) -> PurchaseSettlement:
        settlement = await self.get_purchase_settlement_by_id(settlement_id, company_id)
        if not settlement:
            raise NotFoundException("Liquidación no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        await self.db.execute(
            update(PurchaseSettlement)
            .where(PurchaseSettlement.id == settlement_id, PurchaseSettlement.company_id == company_id)
            .values(**update_data)
        )
        await self.db.commit()
        await self.db.refresh(settlement)
        return settlement
    
    async def update_purchase_settlement_status(self, settlement_id: int, status_data: PurchaseSettlementStatusUpdate, company_id: int) -> PurchaseSettlement:
        settlement = await self.get_purchase_settlement_by_id(settlement_id, company_id)
        if not settlement:
            raise NotFoundException("Liquidación no encontrada")
        if settlement.status == InvoiceStatus.PAID and status_data.status != InvoiceStatus.PAID:
            raise ConflictException("No se puede cambiar el estado de una liquidación pagada")
        if settlement.status == InvoiceStatus.CANCELLED and status_data.status != InvoiceStatus.CANCELLED:
            raise ConflictException("No se puede cambiar el estado de una liquidación cancelada")
        update_data = status_data.model_dump(exclude_unset=True)
        if 'status' in update_data and isinstance(update_data['status'], InvoiceStatus):
            update_data['status'] = update_data['status'].value
        elif 'status' in update_data and isinstance(update_data['status'], str):
            update_data['status'] = update_data['status'].lower()
        if update_data:
            await self.db.execute(
                update(PurchaseSettlement)
                .where(PurchaseSettlement.id == settlement_id, PurchaseSettlement.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(settlement)
        return settlement
    
    async def delete_purchase_settlement(self, settlement_id: int, company_id: int) -> bool:
        settlement = await self.get_purchase_settlement_by_id(settlement_id, company_id)
        if not settlement:
            raise NotFoundException("Liquidación no encontrada")
        if settlement.status != InvoiceStatus.DRAFT:
            raise ConflictException("Solo se pueden eliminar liquidaciones en estado borrador")
        # Revertir stock (restar lo que se sumó)
        for item in settlement.items:
            if item.product_id:
                product_result = await self.db.execute(
                    select(Product).where(Product.id == item.product_id, Product.company_id == company_id)
                )
                product = product_result.scalar_one_or_none()
                if product:
                    product.stock_quantity -= int(item.quantity)
        await self.db.delete(settlement)
        await self.db.commit()
        return True
    
    async def cancel_purchase_settlement(self, settlement_id: int, company_id: int) -> PurchaseSettlement:
        settlement = await self.get_purchase_settlement_by_id(settlement_id, company_id)
        if not settlement:
            raise NotFoundException("Liquidación no encontrada")
        if settlement.status == InvoiceStatus.PAID:
            raise ConflictException("No se puede cancelar una liquidación pagada")
        if settlement.status == InvoiceStatus.CANCELLED:
            raise ConflictException("La liquidación ya está cancelada")
        # Revertir stock al cancelar (restar lo que se sumó)
        if settlement.status != InvoiceStatus.PAID:
            for item in settlement.items:
                if item.product_id:
                    product_result = await self.db.execute(
                        select(Product).where(Product.id == item.product_id, Product.company_id == company_id)
                    )
                    product = product_result.scalar_one_or_none()
                    if product:
                        product.stock_quantity -= int(item.quantity)
        await self.db.execute(
            update(PurchaseSettlement)
            .where(PurchaseSettlement.id == settlement_id, PurchaseSettlement.company_id == company_id)
            .values(status=InvoiceStatus.CANCELLED.value)
        )
        await self.db.commit()
        await self.db.refresh(settlement)
        return settlement


