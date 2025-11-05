from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from decimal import Decimal

from app.core.exceptions import NotFoundException, ConflictException
from app.models.product import Product, ProductStockMovement, StockMovementType
from app.models.warehouse import Warehouse
from app.models.product_stock import ProductStock


class InventoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_product(self, company_id: int, product_id: int) -> Product:
        result = await self.db.execute(
            select(Product).where(Product.company_id == company_id, Product.id == product_id)
        )
        product = result.scalar_one_or_none()
        if not product:
            raise NotFoundException("Producto no encontrado")
        return product

    async def _get_warehouse(self, company_id: int, warehouse_id: int) -> Warehouse:
        result = await self.db.execute(
            select(Warehouse).where(Warehouse.company_id == company_id, Warehouse.id == warehouse_id)
        )
        warehouse = result.scalar_one_or_none()
        if not warehouse:
            raise NotFoundException("Bodega no encontrada")
        return warehouse

    async def _get_or_create_stock(self, product_id: int, warehouse_id: int) -> ProductStock:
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

    async def register_stock_movement(self, company_id: int, data, product_id: int) -> tuple[ProductStock, str]:
        product = await self._get_product(company_id, product_id)
        warehouse = await self._get_warehouse(company_id, data.warehouse_id)

        quantity = Decimal(str(data.quantity))
        if quantity <= 0:
            raise ConflictException("La cantidad debe ser mayor a 0")

        movement_type = StockMovementType(data.type)

        # Obtener stock según tipo de movimiento
        stock = None
        if movement_type in (StockMovementType.INPUT, StockMovementType.ADJUSTMENT):
            # Para entradas/ajustes permitimos crear registro si no existe
            stock = await self._get_or_create_stock(product.id, warehouse.id)
        else:
            # Para salidas/transferencias NO crear stock si no existe
            result = await self.db.execute(
                select(ProductStock).where(
                    ProductStock.product_id == product.id,
                    ProductStock.warehouse_id == warehouse.id,
                )
            )
            stock = result.scalar_one_or_none()
            if not stock:
                raise ConflictException("No hay stock registrado en la bodega seleccionada")

        # Evitar lazy-load en respuestas
        stock.warehouse = warehouse

        if movement_type == StockMovementType.INPUT or movement_type == StockMovementType.ADJUSTMENT:
            new_qty = (stock.quantity or Decimal("0")) + quantity
            stock.quantity = new_qty
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=warehouse.id,
                type=movement_type,
                quantity=quantity,
                balance_after=new_qty,
                note=data.reason,
            )
            self.db.add(movement)

        elif movement_type == StockMovementType.OUTPUT:
            current = stock.quantity or Decimal("0")
            if current - quantity < 0:
                raise ConflictException("No hay suficiente stock disponible en la bodega")
            new_qty = current - quantity
            stock.quantity = new_qty
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=warehouse.id,
                type=movement_type,
                quantity=quantity,
                balance_after=new_qty,
                note=data.reason,
            )
            self.db.add(movement)

        elif movement_type == StockMovementType.TRANSFER:
            if not getattr(data, "target_warehouse_id", None):
                raise ConflictException("target_warehouse_id es requerido para TRANSFER")
            if data.target_warehouse_id == data.warehouse_id:
                raise ConflictException("La bodega destino debe ser diferente a la de origen")
            # Origen (no crear si no existe)
            source_stock = stock
            current = source_stock.quantity or Decimal("0")
            if current - quantity < 0:
                raise ConflictException("No hay suficiente stock en bodega origen")
            source_stock.quantity = current - quantity
            move_out = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=warehouse.id,
                type=StockMovementType.OUTPUT,
                quantity=quantity,
                balance_after=source_stock.quantity,
                note=data.reason,
                reference=f"TRANSFER_TO:{data.target_warehouse_id}",
            )
            self.db.add(move_out)

            # Destino
            target_wh = await self._get_warehouse(company_id, data.target_warehouse_id)
            target_stock = await self._get_or_create_stock(product.id, target_wh.id)
            target_stock.quantity = (target_stock.quantity or Decimal("0")) + quantity
            move_in = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=target_wh.id,
                type=StockMovementType.INPUT,
                quantity=quantity,
                balance_after=target_stock.quantity,
                note=data.reason,
                reference=f"TRANSFER_FROM:{warehouse.id}",
            )
            self.db.add(move_in)

        else:
            raise ConflictException("Tipo de movimiento no soportado")

        await self.db.commit()
        await self.db.refresh(stock)
        return stock, warehouse.name or ""

    async def list_kardex(self, product_id: int, warehouse_id: Optional[int]):
        stmt = select(ProductStockMovement).where(ProductStockMovement.product_id == product_id)
        if warehouse_id:
            stmt = stmt.where(ProductStockMovement.warehouse_id == warehouse_id)
        stmt = stmt.order_by(ProductStockMovement.created_at)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def list_product_stocks(self, company_id: int, product_id: int):
        # Validate product ownership
        await self._get_product(company_id, product_id)
        stmt = (
            select(ProductStock, Warehouse.name)
            .join(Warehouse, ProductStock.warehouse_id == Warehouse.id)
            .where(ProductStock.product_id == product_id)
        )
        result = await self.db.execute(stmt)
        return result.all()  # List[Tuple[ProductStock, str]]

    async def adjust_stock_to(self, company_id: int, product_id: int, warehouse_id: int, new_stock: Decimal, reason: Optional[str] = None) -> tuple[ProductStock, str]:
        product = await self._get_product(company_id, product_id)
        warehouse = await self._get_warehouse(company_id, warehouse_id)
        stock = await self._get_or_create_stock(product.id, warehouse.id)
        # Evitar lazy-load en respuestas
        stock.warehouse = warehouse

        current = stock.quantity or Decimal("0")
        target = Decimal(str(new_stock))

        if target == current:
            return stock

        if target > current:
            delta = target - current
            stock.quantity = target
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=warehouse.id,
                type=StockMovementType.ADJUSTMENT,
                quantity=delta,
                balance_after=target,
                note=reason,
            )
            self.db.add(movement)
        else:
            delta = current - target
            stock.quantity = target
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=warehouse.id,
                type=StockMovementType.OUTPUT,
                quantity=delta,
                balance_after=target,
                note=reason,
            )
            self.db.add(movement)

        await self.db.commit()
        await self.db.refresh(stock)
        return stock, warehouse.name or ""


