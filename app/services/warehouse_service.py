from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.warehouse import Warehouse
from app.models.product import Product
from app.models.product_stock import ProductStock


class WarehouseService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_warehouse(self, company_id: int, data) -> Warehouse:
        warehouse = Warehouse(company_id=company_id, **data.model_dump())
        self.db.add(warehouse)
        await self.db.commit()
        await self.db.refresh(warehouse)
        return warehouse

    async def list_warehouses(self, company_id: int):
        result = await self.db.execute(select(Warehouse).where(Warehouse.company_id == company_id))
        return result.scalars().all()

    async def list_warehouses_with_products(self, company_id: int):
        # 1) Traer todas las bodegas de la empresa
        wh_result = await self.db.execute(
            select(Warehouse.id, Warehouse.name).where(Warehouse.company_id == company_id)
        )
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
                # Seguridad defensiva; debería existir por el where anterior.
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


