from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from datetime import datetime

from app.core.exceptions import NotFoundException, ConflictException, ValidationException
from app.models.product import ProductCut, ProductCutItem, ProductCutStatus, Product
from app.models.warehouse import Warehouse
from app.schemas.product_cut import ProductCutCreate, ProductCutUpdate, ProductCutSearch
from app.schemas.common import PaginationParams
from app.services.inventory_service import InventoryService
from app.schemas.stock import StockMovementCreate


class ProductCutService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.inventory_service = InventoryService(db)

    async def get_product_cut(self, cut_id: int, company_id: int) -> Optional[ProductCut]:
        """Obtener un corte de producto por ID y empresa"""
        result = await self.db.execute(
            select(ProductCut)
            .options(
                selectinload(ProductCut.origin_warehouse),
                selectinload(ProductCut.destination_warehouse),
                selectinload(ProductCut.created_by),
                selectinload(ProductCut.authorized_by),
                selectinload(ProductCut.items).selectinload(ProductCutItem.product)
            )
            .where(ProductCut.id == cut_id, ProductCut.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_product_cuts(
        self, 
        company_id: int, 
        pagination: PaginationParams, 
        search_params: Optional[ProductCutSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[ProductCut], int]:
        """Obtener lista de cortes con paginación y filtros avanzados"""
        query = (
            select(ProductCut)
            .options(
                selectinload(ProductCut.origin_warehouse),
                selectinload(ProductCut.destination_warehouse),
                selectinload(ProductCut.created_by),
                selectinload(ProductCut.authorized_by),
                selectinload(ProductCut.items).selectinload(ProductCutItem.product)
            )
            .where(ProductCut.company_id == company_id)
        )
        
        if point_emission_id:
            query = query.where(ProductCut.point_emission_id == point_emission_id)
        
        # Aplicar filtros avanzados
        if search_params:
            if search_params.status:
                query = query.where(ProductCut.status == search_params.status)
            if search_params.origin_warehouse_id:
                query = query.where(ProductCut.origin_warehouse_id == search_params.origin_warehouse_id)
            if search_params.destination_warehouse_id:
                query = query.where(ProductCut.destination_warehouse_id == search_params.destination_warehouse_id)
            if search_params.created_by_id:
                query = query.where(ProductCut.created_by_id == search_params.created_by_id)
            if search_params.authorized_by_id:
                query = query.where(ProductCut.authorized_by_id == search_params.authorized_by_id)
            if search_params.start_date:
                query = query.where(ProductCut.created_at >= search_params.start_date)
            if search_params.end_date:
                from datetime import timedelta
                query = query.where(ProductCut.created_at < search_params.end_date + timedelta(days=1))
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(ProductCut.observations.ilike(search_term))

        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Paginación y orden
        query = query.order_by(ProductCut.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        cuts = result.scalars().all()
        
        return cuts, total

    async def create_product_cut(
        self, 
        cut_data: ProductCutCreate, 
        company_id: int, 
        user_id: int,
        point_emission_id: Optional[int] = None
    ) -> ProductCut:
        """Crear un nuevo corte de producto"""
        if cut_data.origin_warehouse_id == cut_data.destination_warehouse_id:
            raise ValidationException("La bodega de origen debe ser diferente a la de destino")

        # Validar existencia de bodegas
        for wh_id in [cut_data.origin_warehouse_id, cut_data.destination_warehouse_id]:
            result = await self.db.execute(select(Warehouse).where(Warehouse.id == wh_id, Warehouse.company_id == company_id))
            if not result.scalar_one_or_none():
                raise NotFoundException(f"Bodega ID {wh_id} no encontrada")

        # Crear el encabezado
        cut = ProductCut(
            company_id=company_id,
            origin_warehouse_id=cut_data.origin_warehouse_id,
            destination_warehouse_id=cut_data.destination_warehouse_id,
            created_by_id=user_id,
            point_emission_id=point_emission_id,
            status=ProductCutStatus.PENDING,
            observations=cut_data.observations
        )
        self.db.add(cut)
        await self.db.flush()

        # Crear los items
        for item_data in cut_data.items:
            # Validar existencia de producto
            result = await self.db.execute(select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id))
            if not result.scalar_one_or_none():
                raise NotFoundException(f"Producto ID {item_data.product_id} no encontrado")

            item = ProductCutItem(
                product_cut_id=cut.id,
                product_id=item_data.product_id,
                quantity=item_data.quantity
            )
            self.db.add(item)

        await self.db.commit()
        return await self.get_product_cut(cut.id, company_id)

    async def authorize_product_cut(self, cut_id: int, company_id: int, user_id: int) -> ProductCut:
        """Autorizar un corte de producto y realizar movimientos de stock"""
        cut = await self.get_product_cut(cut_id, company_id)
        if not cut:
            raise NotFoundException("Corte de producto no encontrado")
        
        if cut.status != ProductCutStatus.PENDING:
            raise ConflictException(f"El corte no puede ser autorizado porque su estado es {cut.status}")

        # Realizar movimientos de stock para cada item
        for item in cut.items:
            movement_data = StockMovementCreate(
                warehouse_id=cut.origin_warehouse_id,
                type="TRANSFER",
                quantity=item.quantity,
                reason=f"Product Cut Authorization #{cut.id}",
                target_warehouse_id=cut.destination_warehouse_id,
                observation=f"Cut ID: {cut.id}"
            )
            
            # Registrar movimiento sin commit (se hará al final)
            await self.inventory_service.register_stock_movement(
                company_id=company_id,
                data=movement_data,
                product_id=item.product_id,
                commit=False,
                point_emission_id=cut.point_emission_id
            )

        # Actualizar estado del corte
        cut.status = ProductCutStatus.AUTHORIZED
        cut.authorized_by_id = user_id
        cut.authorized_at = datetime.now()

        await self.db.commit()
        return await self.get_product_cut(cut.id, company_id)

    async def cancel_product_cut(self, cut_id: int, company_id: int) -> ProductCut:
        """Cancelar un corte de producto (solo si está PENDING)"""
        cut = await self.get_product_cut(cut_id, company_id)
        if not cut:
            raise NotFoundException("Corte de producto no encontrado")
        
        if cut.status != ProductCutStatus.PENDING:
            raise ConflictException(f"El corte no puede ser cancelado porque su estado es {cut.status}")

        cut.status = ProductCutStatus.CANCELLED
        await self.db.commit()
        return await self.get_product_cut(cut.id, company_id)

    async def update_product_cut(self, cut_id: int, cut_data: ProductCutUpdate, company_id: int) -> ProductCut:
        """Actualizar un corte de producto (solo si está PENDING)"""
        cut = await self.get_product_cut(cut_id, company_id)
        if not cut:
            raise NotFoundException("Corte de producto no encontrado")
        
        if cut.status != ProductCutStatus.PENDING:
            raise ConflictException(f"El corte no puede ser actualizado porque su estado es {cut.status}")

        # Actualizar campos básicos
        if cut_data.origin_warehouse_id is not None:
            cut.origin_warehouse_id = cut_data.origin_warehouse_id
        if cut_data.destination_warehouse_id is not None:
            cut.destination_warehouse_id = cut_data.destination_warehouse_id
        if cut_data.observations is not None:
            cut.observations = cut_data.observations
        
        if cut.origin_warehouse_id == cut.destination_warehouse_id:
            raise ValidationException("La bodega de origen debe ser diferente a la de destino")

        # Actualizar items (Upsert logic)
        if cut_data.items is not None:
            # Obtener items actuales en un diccionario por product_id
            current_items = {item.product_id: item for item in cut.items}
            
            for item_data in cut_data.items:
                if item_data.product_id in current_items:
                    # Actualizar cantidad
                    current_items[item_data.product_id].quantity = item_data.quantity
                else:
                    # Crear nuevo item
                    # Validar existencia de producto
                    result = await self.db.execute(select(Product).where(Product.id == item_data.product_id, Product.company_id == company_id))
                    if not result.scalar_one_or_none():
                        raise NotFoundException(f"Producto ID {item_data.product_id} no encontrado")

                    new_item = ProductCutItem(
                        product_cut_id=cut.id,
                        product_id=item_data.product_id,
                        quantity=item_data.quantity
                    )
                    self.db.add(new_item)

        await self.db.commit()
        return await self.get_product_cut(cut.id, company_id)

    async def delete_product_cut(self, cut_id: int, company_id: int) -> bool:
        """Eliminar un corte de producto permanentemente (solo si está PENDING)"""
        cut = await self.get_product_cut(cut_id, company_id)
        if not cut:
            raise NotFoundException("Corte de producto no encontrado")
        
        if cut.status != ProductCutStatus.PENDING:
            raise ConflictException(f"El corte no puede ser eliminado porque su estado es {cut.status}")

        await self.db.delete(cut)
        await self.db.commit()
        return True
