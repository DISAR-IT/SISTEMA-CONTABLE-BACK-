from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, update, delete
from app.core.exceptions import NotFoundException, ConflictException
from app.schemas.warehouse import WarehouseUpdate

from app.models.warehouse import Warehouse
from app.models.product import Product
from app.models.product_stock import ProductStock


class WarehouseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_warehouse(self, company_id: int, data, point_emission_id: Optional[int] = None) -> Warehouse:
        warehouse = Warehouse(company_id=company_id, point_emission_id=point_emission_id, **data.model_dump())
        self.db.add(warehouse)
        await self.db.commit()
        await self.db.refresh(warehouse)
        return warehouse

    async def get_warehouses(self, company_id: int, point_emission_id: Optional[int] = None):
        query = select(Warehouse).where(Warehouse.company_id == company_id)
        if point_emission_id:
            query = query.where(Warehouse.point_emission_id == point_emission_id)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_warehouses_with_products(self, company_id: int, point_emission_id: Optional[int] = None):
        # 1) Traer todas las bodegas de la empresa
        query = select(Warehouse.id, Warehouse.name).where(Warehouse.company_id == company_id)
        if point_emission_id:
            query = query.where(Warehouse.point_emission_id == point_emission_id)
        wh_result = await self.db.execute(query)
        warehouses = wh_result.all()  # List[Tuple[int, str]]
        warehouse_map: dict[int, dict] = {
            wid: {"id": wid, "name": wname, "products": []} for (wid, wname) in warehouses
        }

        if not warehouse_map:
            return []

        # 2) Traer los productos por bodega (solo los que tienen registro de stock)
        stmt = (
            select(
                ProductStock.warehouse_id,
                Product.id,
                Product.code,
                Product.name,
                ProductStock.quantity,
                Product.unit_price,
                Product.apply_iva,
            )
            .join(Warehouse, Warehouse.id == ProductStock.warehouse_id)
            .join(Product, Product.id == ProductStock.product_id)
            .where(
                and_(
                    Warehouse.company_id == company_id,
                    Product.company_id == company_id,
                )
            )
        )
        rows = await self.db.execute(stmt)
        for warehouse_id, product_id, code, name, quantity, unit_price, apply_iva in rows.all():
            wh = warehouse_map.get(warehouse_id)
            if wh is None:
                continue
            wh["products"].append(
                {
                    "id": product_id,
                    "code": code,
                    "name": name,
                    "stock": quantity,
                    "unit_price": unit_price,
                    "apply_iva": apply_iva,
                }
            )

        # 3) Devolver listado
        return list(warehouse_map.values())

    async def get_warehouse_by_id(self, warehouse_id: int, company_id: int) -> Optional[Warehouse]:
        warehouse = await self.db.execute(
            select(Warehouse).where(Warehouse.id == warehouse_id, Warehouse.company_id == company_id)
        )
        return warehouse.scalar_one_or_none()

    async def update_warehouse(self, warehouse_id: int, company_id: int, data: WarehouseUpdate) -> Warehouse:
        warehouse = await self.get_warehouse_by_id(warehouse_id, company_id)
        if not warehouse:
            raise NotFoundException("Bodega no encontrada")
            
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Warehouse)
                .where(Warehouse.id == warehouse_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(warehouse)
        return warehouse

    async def delete_warehouse(self, warehouse_id: int, company_id: int) -> bool:
        warehouse = await self.get_warehouse_by_id(warehouse_id, company_id)
        if not warehouse:
            raise NotFoundException("Bodega no encontrada")
            
        # Verificar si tiene stock
        stock_check = await self.db.execute(
            select(ProductStock).where(ProductStock.warehouse_id == warehouse_id, ProductStock.quantity > 0)
        )
        if stock_check.first():
            raise ConflictException("No se puede eliminar la bodega porque tiene productos con stock")

        from app.models.product import ProductStockMovement
        move_check = await self.db.execute(
            select(ProductStockMovement).where(ProductStockMovement.warehouse_id == warehouse_id).limit(1)
        )
        if move_check.first():
             raise ConflictException("No se puede eliminar la bodega porque tiene movimientos de stock asociados")

        # Eliminar stocks en 0 si existen (para limpiar)
        await self.db.execute(
            delete(ProductStock).where(ProductStock.warehouse_id == warehouse_id)
        )
        
        await self.db.execute(
            delete(Warehouse).where(Warehouse.id == warehouse_id)
        )
        await self.db.commit()
        return True

    async def activate_warehouse(self, warehouse_id: int, company_id: int) -> Warehouse:
        warehouse = await self.get_warehouse_by_id(warehouse_id, company_id)
        if not warehouse:
            raise NotFoundException("Bodega no encontrada")
        
        await self.db.execute(
            update(Warehouse)
            .where(Warehouse.id == warehouse_id, Warehouse.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(warehouse)
        return warehouse

    async def deactivate_warehouse(self, warehouse_id: int, company_id: int) -> Warehouse:
        warehouse = await self.get_warehouse_by_id(warehouse_id, company_id)
        if not warehouse:
            raise NotFoundException("Bodega no encontrada")
        
        await self.db.execute(
            update(Warehouse)
            .where(Warehouse.id == warehouse_id, Warehouse.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(warehouse)
        return warehouse
