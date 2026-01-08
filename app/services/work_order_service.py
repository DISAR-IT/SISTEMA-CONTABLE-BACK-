from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import datetime

from app.core.exceptions import NotFoundException, ConflictException
from app.models.work_order import WorkOrder, WorkOrderItem, WorkOrderStatus
from app.models.client import Client
from app.models.vehicle import Vehicle
from app.models.user import User
from app.models.product import Product, ProductStockMovement, StockMovementType
from app.models.product_stock import ProductStock
from app.models.service import Service
from app.schemas.work_order import WorkOrderCreate, WorkOrderUpdate, WorkOrderSearch
from app.schemas.common import PaginationParams


class WorkOrderService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def _get_next_work_order_number(self, company_id: int) -> str:
        """Generate next work order number in format OT-000001"""
        result = await self.db.execute(
            select(WorkOrder)
            .where(WorkOrder.company_id == company_id)
            .order_by(WorkOrder.id.desc())
            .limit(1)
        )
        last_work_order = result.scalar_one_or_none()
        
        if not last_work_order or not last_work_order.work_order_number:
            return "OT-000001"
        
        try:
            # Extract number from format OT-000001
            last_num_str = str(last_work_order.work_order_number)
            if '-' in last_num_str:
                parts = last_num_str.split('-')
                if len(parts) == 2:
                    last_seq = int(parts[1])
                    next_seq = str(last_seq + 1).zfill(6)
                    return f"OT-{next_seq}"
            # Fallback: extract digits
            digits = "".join(ch for ch in last_num_str if ch.isdigit())
            if digits:
                last_seq = int(digits)
                next_seq = str(last_seq + 1).zfill(6)
                return f"OT-{next_seq}"
            return "OT-000001"
        except Exception:
            return "OT-000001"
    
    async def get_work_order_by_id(self, work_order_id: int, company_id: int) -> Optional[WorkOrder]:
        """Get work order by ID and company"""
        result = await self.db.execute(
            select(WorkOrder)
            .options(
                selectinload(WorkOrder.client),
                selectinload(WorkOrder.vehicle),
                selectinload(WorkOrder.technician),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.product),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.service),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.warehouse)
            )
            .where(WorkOrder.id == work_order_id, WorkOrder.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_work_orders(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[WorkOrderSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[WorkOrder], int]:
        """Get list of work orders with pagination filtered by company"""
        query = select(WorkOrder).where(WorkOrder.company_id == company_id)
        
        if point_emission_id:
            query = query.where(WorkOrder.point_emission_id == point_emission_id)
        
        # Apply filters
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(WorkOrder.work_order_number.ilike(search_term))
            if search_params.client_id:
                query = query.where(WorkOrder.client_id == search_params.client_id)
            if search_params.vehicle_id:
                query = query.where(WorkOrder.vehicle_id == search_params.vehicle_id)
            if search_params.technician_id:
                query = query.where(WorkOrder.technician_id == search_params.technician_id)
            if search_params.status:
                query = query.where(WorkOrder.status == search_params.status)
            if search_params.start_date:
                query = query.where(WorkOrder.start_time >= search_params.start_date)
            if search_params.end_date:
                query = query.where(WorkOrder.start_time <= search_params.end_date)
        
        # Count total
        count_query = select(func.count(WorkOrder.id)).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Apply pagination
        query = query.options(
            selectinload(WorkOrder.client),
            selectinload(WorkOrder.vehicle),
            selectinload(WorkOrder.technician),
            selectinload(WorkOrder.items).selectinload(WorkOrderItem.product),
            selectinload(WorkOrder.items).selectinload(WorkOrderItem.service),
            selectinload(WorkOrder.items).selectinload(WorkOrderItem.warehouse)
        )
        query = query.order_by(WorkOrder.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        work_orders = result.scalars().all()
        
        return work_orders, total
    
    async def create_work_order(self, work_order_data: WorkOrderCreate, company_id: int, point_emission_id: Optional[int] = None) -> WorkOrder:
        """Create new work order"""
        # Verify client exists and belongs to company
        client = (await self.db.execute(
            select(Client).where(Client.id == work_order_data.client_id, Client.company_id == company_id)
        )).scalar_one_or_none()
        
        if not client:
            raise NotFoundException("Client not found")
        
        # Verify vehicle exists and belongs to company and client
        vehicle = (await self.db.execute(
            select(Vehicle).where(
                Vehicle.id == work_order_data.vehicle_id,
                Vehicle.company_id == company_id,
                Vehicle.client_id == work_order_data.client_id
            )
        )).scalar_one_or_none()
        
        if not vehicle:
            raise NotFoundException("Vehicle not found or does not belong to client")
        
        # Verify technician (user) exists and belongs to company
        technician = (await self.db.execute(
            select(User).where(User.id == work_order_data.technician_id, User.company_id == company_id)
        )).scalar_one_or_none()
        
        if not technician:
            raise NotFoundException("Technician not found")
        
        # Generate work order number
        work_order_number = await self._get_next_work_order_number(company_id)
        
        # Create work order
        work_order_dict = work_order_data.dict(exclude={'items'})
        work_order_dict['company_id'] = company_id
        work_order_dict['point_emission_id'] = point_emission_id
        work_order_dict['work_order_number'] = work_order_number
        work_order = WorkOrder(**work_order_dict)
        
        # Calculate duration if end_time is provided
        if work_order.end_time:
            work_order.calculate_duration()
        
        self.db.add(work_order)
        await self.db.flush()  # Flush to get the ID
        
        # Create items
        total_products = Decimal(0)
        total_services = Decimal(0)
        
        for item_data in work_order_data.items:
            # Verify product or service exists if provided
            if item_data.product_id:
                product = (await self.db.execute(
                    select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id)
                )).scalar_one_or_none()
                if not product:
                    raise NotFoundException(f"Product with ID {item_data.product_id} not found")
                if not item_data.code:
                    item_data.code = product.code
            
            if item_data.service_id:
                service = (await self.db.execute(
                    select(Service).where(Service.id == item_data.service_id, Service.company_id == company_id)
                )).scalar_one_or_none()
                if not service:
                    raise NotFoundException(f"Service with ID {item_data.service_id} not found")
                if not item_data.code:
                    item_data.code = service.code
            
            item_dict = item_data.dict()
            item_dict['work_order_id'] = work_order.id
            item = WorkOrderItem(**item_dict)
            self.db.add(item)
            
            # Calculate totals
            if item_data.product_id:
                total_products += item_data.total_amount
            elif item_data.service_id:
                total_services += item_data.total_amount
        
        # Update totals
        work_order.total_products = total_products
        work_order.total_services = total_services
        work_order.total_amount = total_products + total_services
        
        await self.db.commit()
        await self.db.refresh(work_order)
        
        # Reload with relationships
        return await self.get_work_order_by_id(work_order.id, company_id)
    
    async def _get_or_create_stock(self, product_id: int, warehouse_id: int) -> ProductStock:
        """Get or create stock record for a product in a warehouse"""
        result = await self.db.execute(
            select(ProductStock).where(
                ProductStock.product_id == product_id,
                ProductStock.warehouse_id == warehouse_id,
            )
        )
        stock = result.scalar_one_or_none()
        if not stock:
            stock = ProductStock(product_id=product_id, warehouse_id=warehouse_id, quantity=Decimal("0"))
            self.db.add(stock)
            await self.db.flush()
        return stock
    
    async def _create_stock_movements_for_completed_order(
        self, 
        work_order: WorkOrder, 
        company_id: int, 
        point_emission_id: Optional[int] = None
    ):
        """Create stock output movements for products in a completed work order"""
        # Only process if work order has items with products
        if not work_order.items:
            return
        
        for item in work_order.items:
            # Only process items that have a product_id
            if not item.product_id:
                continue
            
            # Skip if no warehouse is specified
            if not item.warehouse_id:
                continue
            
            # Get product to verify it exists and belongs to company
            product = (await self.db.execute(
                select(Product).where(Product.id == item.product_id, Product.company_id == company_id)
            )).scalar_one_or_none()
            
            if not product:
                continue  # Skip if product not found
            
            # Get stock for this product and warehouse
            result = await self.db.execute(
                select(ProductStock).where(
                    ProductStock.product_id == item.product_id,
                    ProductStock.warehouse_id == item.warehouse_id,
                )
            )
            stock = result.scalar_one_or_none()
            
            if not stock:
                raise ConflictException(
                    f"No hay stock registrado para el producto {product.name} (ID: {item.product_id}) "
                    f"en la bodega seleccionada (ID: {item.warehouse_id})"
                )
            
            # Check if there's enough stock
            current_stock = stock.quantity or Decimal("0")
            quantity_to_output = Decimal(str(item.quantity))
            
            if current_stock - quantity_to_output < 0:
                raise ConflictException(
                    f"No hay suficiente stock disponible para el producto {product.name} (ID: {item.product_id}). "
                    f"Stock actual: {current_stock}, Cantidad requerida: {quantity_to_output}"
                )
            
            # Update stock
            new_stock = current_stock - quantity_to_output
            stock.quantity = new_stock
            
            # Create stock movement record
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=item.product_id,
                warehouse_id=item.warehouse_id,
                type=StockMovementType.OUTPUT,
                quantity=quantity_to_output,
                balance_after=new_stock,
                reference=work_order.work_order_number,  # Reference to work order number
                note=f"Salida por orden de trabajo {work_order.work_order_number}",
                observation=f"Orden de trabajo: {work_order.work_order_number}",
                point_emission_id=point_emission_id or work_order.point_emission_id,
            )
            self.db.add(movement)
    
    async def update_work_order(self, work_order_id: int, work_order_data: WorkOrderUpdate, company_id: int) -> WorkOrder:
        """Update work order"""
        work_order = await self.get_work_order_by_id(work_order_id, company_id)
        if not work_order:
            raise NotFoundException("Work order not found")
        
        # Store previous status to detect changes
        previous_status = work_order.status
        
        # Verify related entities if being updated
        if work_order_data.client_id:
            client = (await self.db.execute(
                select(Client).where(Client.id == work_order_data.client_id, Client.company_id == company_id)
            )).scalar_one_or_none()
            if not client:
                raise NotFoundException("Client not found")
        
        if work_order_data.vehicle_id:
            vehicle = (await self.db.execute(
                select(Vehicle).where(
                    Vehicle.id == work_order_data.vehicle_id,
                    Vehicle.company_id == company_id
                )
            )).scalar_one_or_none()
            if not vehicle:
                raise NotFoundException("Vehicle not found")
        
        if work_order_data.technician_id:
            technician = (await self.db.execute(
                select(User).where(User.id == work_order_data.technician_id, User.company_id == company_id)
            )).scalar_one_or_none()
            if not technician:
                raise NotFoundException("Technician not found")
        
        # Update work order fields
        update_data = work_order_data.dict(exclude_unset=True, exclude={'items'})
        if update_data:
            for key, value in update_data.items():
                setattr(work_order, key, value)
            
            # Recalculate duration if times changed
            if work_order.end_time:
                work_order.calculate_duration()
        
        # Update items if provided
        if work_order_data.items is not None:
            # Delete existing items
            await self.db.execute(
                delete(WorkOrderItem).where(WorkOrderItem.work_order_id == work_order_id)
            )
            
            # Create new items
            total_products = Decimal(0)
            total_services = Decimal(0)
            
            for item_data in work_order_data.items:
                # Verify product or service exists if provided
                if item_data.product_id:
                    product = (await self.db.execute(
                        select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id)
                    )).scalar_one_or_none()
                    if not product:
                        raise NotFoundException(f"Product with ID {item_data.product_id} not found")
                    if not item_data.code:
                        item_data.code = product.code
                
                if item_data.service_id:
                    service = (await self.db.execute(
                        select(Service).where(Service.id == item_data.service_id, Service.company_id == company_id)
                    )).scalar_one_or_none()
                    if not service:
                        raise NotFoundException(f"Service with ID {item_data.service_id} not found")
                    if not item_data.code:
                        item_data.code = service.code
                
                item_dict = item_data.dict()
                item_dict['work_order_id'] = work_order_id
                item = WorkOrderItem(**item_dict)
                self.db.add(item)
                
                # Calculate totals
                if item_data.product_id:
                    total_products += item_data.total_amount
                elif item_data.service_id:
                    total_services += item_data.total_amount
            
            # Update totals
            work_order.total_products = total_products
            work_order.total_services = total_services
            work_order.total_amount = total_products + total_services
            
            # Flush to ensure new items are available in the session
            await self.db.flush()
            
            # Reload items to ensure they're available for stock movement creation
            await self.db.refresh(work_order, ['items'])
        
        # Check if status changed to COMPLETED
        if (previous_status != WorkOrderStatus.COMPLETED and 
            work_order.status == WorkOrderStatus.COMPLETED):
            # Ensure items are loaded
            if not hasattr(work_order, 'items') or work_order.items is None:
                # Reload work order with items
                work_order = await self.get_work_order_by_id(work_order_id, company_id)
            
            # Create stock movements for products in the work order
            await self._create_stock_movements_for_completed_order(
                work_order=work_order,
                company_id=company_id,
                point_emission_id=work_order.point_emission_id
            )
        
        await self.db.commit()
        await self.db.refresh(work_order)
        
        # Reload with relationships
        return await self.get_work_order_by_id(work_order_id, company_id)
    
    async def delete_work_order(self, work_order_id: int, company_id: int) -> bool:
        """Delete work order permanently"""
        work_order = await self.get_work_order_by_id(work_order_id, company_id)
        if not work_order:
            raise NotFoundException("Work order not found")
        
        # Delete items first (cascade should handle this, but explicit is better)
        await self.db.execute(
            delete(WorkOrderItem).where(WorkOrderItem.work_order_id == work_order_id)
        )
        
        # Delete work order
        await self.db.execute(
            delete(WorkOrder)
            .where(WorkOrder.id == work_order_id, WorkOrder.company_id == company_id)
        )
        await self.db.commit()
        
        return True
