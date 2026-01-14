from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_, func, case, delete
from sqlalchemy.orm import selectinload
from typing import Optional, List
from decimal import Decimal
from datetime import date, datetime, timedelta

from app.core.exceptions import NotFoundException, ConflictException
from app.models.product import Product, ProductStockMovement, StockMovementType
from app.models.warehouse import Warehouse
from app.models.product_stock import ProductStock
from app.models.price_type import ProductPrice, PriceType
from app.schemas.stock import StockMovementCreate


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

    async def register_stock_movement(self, company_id: int, data, product_id: int, commit: bool = True, point_emission_id: Optional[int] = None) -> tuple[ProductStock, str]:
        product = await self._get_product(company_id, product_id)
        warehouse = await self._get_warehouse(company_id, data.warehouse_id)

        movement_type = StockMovementType(data.type)
        quantity = Decimal(str(data.quantity))

        # Validación de cantidad según tipo:
        # - INPUT/OUTPUT/TRANSFER requieren cantidad > 0 (delta)
        # - ADJUSTMENT interpreta quantity como "stock final" permitido >= 0
        if movement_type == StockMovementType.ADJUSTMENT:
            if quantity < 0:
                raise ConflictException("El stock objetivo no puede ser negativo")
        else:
            if quantity <= 0:
                raise ConflictException("La cantidad debe ser mayor a 0")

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

        if movement_type == StockMovementType.INPUT:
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
                observation=getattr(data, "observation", None),
                point_emission_id=point_emission_id,
            )
            self.db.add(movement)

        elif movement_type == StockMovementType.ADJUSTMENT:
            # ADJUSTMENT: quantity representa el stock final deseado (no se suma).
            current = stock.quantity or Decimal("0")
            target = quantity
            delta = target - current
            stock.quantity = target

            # Registramos siempre como ADJUSTMENT independientemente de si es incremento o decremento
            record_qty = abs(delta)

            if record_qty != 0:
                movement = ProductStockMovement(
                    company_id=company_id,
                    product_id=product.id,
                    warehouse_id=warehouse.id,
                    type=StockMovementType.ADJUSTMENT,
                    quantity=record_qty,
                    balance_after=target,
                    note=data.reason,
                    observation=getattr(data, "observation", None),
                    point_emission_id=point_emission_id,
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
                observation=getattr(data, "observation", None),
                point_emission_id=point_emission_id,
            )
            self.db.add(movement)

        elif movement_type == StockMovementType.TRANSFER:
            if not getattr(data, "target_warehouse_id", None):
                raise ConflictException("target_warehouse_id es requerido para TRANSFER")
            if data.target_warehouse_id == data.warehouse_id:
                raise ConflictException("La bodega destino debe ser diferente a la de origen")
            
            # Obtener bodega destino primero para usar su nombre en la referencia
            target_wh = await self._get_warehouse(company_id, data.target_warehouse_id)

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
                type=movement_type,  # TRANSFER
                quantity=quantity,
                balance_after=source_stock.quantity,
                note=data.reason,
                observation=getattr(data, "observation", None),
                reference=f"Transferido a: {target_wh.name}",
                point_emission_id=point_emission_id,
            )
            self.db.add(move_out)

            # Destino
            target_stock = await self._get_or_create_stock(product.id, target_wh.id)
            target_stock.quantity = (target_stock.quantity or Decimal("0")) + quantity
            move_in = ProductStockMovement(
                company_id=company_id,
                product_id=product.id,
                warehouse_id=target_wh.id,
                type=movement_type,  # TRANSFER
                quantity=quantity,
                balance_after=target_stock.quantity,
                note=data.reason,
                observation=getattr(data, "observation", None),
                reference=f"Transferido desde: {warehouse.name}",
                point_emission_id=point_emission_id,
            )
            self.db.add(move_in)

        else:
            raise ConflictException("Tipo de movimiento no soportado")

        if commit:
            await self.db.commit()
            await self.db.refresh(stock)
        return stock, warehouse.name or ""

    async def register_stock_movements_batch(self, company_id: int, batch_data, point_emission_id: Optional[int] = None):
        """
        Registra múltiples movimientos de stock en una sola transacción
        """
        results = []
        for item in batch_data.items:
            # Creamos el objeto de datos individual combinando datos generales y del item
            movement_data = StockMovementCreate(
                warehouse_id=batch_data.warehouse_id,
                type=batch_data.type,
                quantity=item.quantity,
                reason=batch_data.reason,
                reference_id=batch_data.reference_id,
                target_warehouse_id=batch_data.target_warehouse_id,
                observation=batch_data.observation
            )
            
            # Reutilizamos la lógica de uno en uno pero sin commit individual
            stock, warehouse_name = await self.register_stock_movement(
                company_id=company_id,
                data=movement_data,
                product_id=item.product_id,
                commit=False,
                point_emission_id=point_emission_id
            )
            
            # Asegurar que el objeto esté cargado antes de acceder a sus atributos (evita MissingGreenlet)
            await self.db.flush()
            await self.db.refresh(stock)

            results.append({
                "product_id": item.product_id,
                "warehouse_id": stock.warehouse_id,
                "warehouse_name": warehouse_name,
                "quantity": stock.quantity,
                "updated_at": stock.updated_at
            })
        
        # Commit final de toda la transacción
        await self.db.commit()
        return results

    async def list_kardex(self, product_id: int, warehouse_id: Optional[int]):
        stmt = select(ProductStockMovement).where(ProductStockMovement.product_id == product_id).options(
            selectinload(ProductStockMovement.product),
            selectinload(ProductStockMovement.warehouse)
        )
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

    async def adjust_stock_to(self, company_id: int, product_id: int, warehouse_id: int, new_stock: Decimal, reason: Optional[str] = None, type_adjustment: Optional[str] = None, observation: Optional[str] = None, point_emission_id: Optional[int] = None, commit: bool = True) -> tuple[ProductStock, str]:
        product = await self._get_product(company_id, product_id)
        warehouse = await self._get_warehouse(company_id, warehouse_id)
        stock = await self._get_or_create_stock(product.id, warehouse.id)
        # Evitar lazy-load en respuestas
        stock.warehouse = warehouse

        current = stock.quantity or Decimal("0")
        adjustment_val = Decimal(str(new_stock))

        # Validación: El monto del ajuste debe ser positivo
        if adjustment_val <= 0:
            raise ConflictException("La cantidad del ajuste debe ser mayor a cero")

        # Lógica basada en tipo de ajuste (ingreso/egreso) como delta
        adj_type = type_adjustment.lower() if type_adjustment else None
        
        if adj_type == "ingreso":
            target = current + adjustment_val
            record_qty = adjustment_val
        elif adj_type == "egreso":
            target = current - adjustment_val
            if target < 0:
                raise ConflictException(f"El ajuste de egreso dejaría el stock en negativo (Actual: {current})")
            record_qty = adjustment_val
        else:
            # Lógica tradicional: new_stock es el stock final deseado
            target = adjustment_val
            if target == current:
                return stock, warehouse.name or ""
            record_qty = abs(target - current)

        stock.quantity = target
        movement = ProductStockMovement(
            company_id=company_id,
            product_id=product.id,
            warehouse_id=warehouse.id,
            type=StockMovementType.ADJUSTMENT,
            quantity=record_qty,
            balance_after=target,
            note=reason,
            type_adjustment=type_adjustment,
            observation=observation,
            point_emission_id=point_emission_id,
        )
        self.db.add(movement)

        if commit:
            await self.db.commit()
            await self.db.refresh(stock)
        return stock, warehouse.name or ""

    async def list_total_kardex(
        self,
        company_id: int,
        warehouse_ids: Optional[List[int]] = None,
        product_ids: Optional[List[int]] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None,
    ):
        """
        Lista el kardex total de todos los productos por bodega con filtros opcionales.
        
        Args:
            company_id: ID de la empresa
            warehouse_ids: Lista opcional de IDs de bodegas. Si es None, muestra todas.
            product_ids: Lista opcional de IDs de productos. Si es None, muestra todos.
            fecha_desde: Fecha de inicio para filtrar (considera movimientos y creación de productos)
            fecha_hasta: Fecha de fin para filtrar (considera movimientos y creación de productos)
            point_emission_id: ID del punto de emisión para filtrar
        
        Returns:
            Lista de tuplas (ProductStockMovement, Product, Warehouse)
        """
        # Construir la consulta base con joins
        stmt = (
            select(ProductStockMovement, Product, Warehouse)
            .join(Product, ProductStockMovement.product_id == Product.id)
            .outerjoin(Warehouse, ProductStockMovement.warehouse_id == Warehouse.id)
            .where(ProductStockMovement.company_id == company_id)
        )
        
        if point_emission_id:
            stmt = stmt.where(ProductStockMovement.point_emission_id == point_emission_id)
        
        # Filtrar por bodegas
        if warehouse_ids:
            stmt = stmt.where(ProductStockMovement.warehouse_id.in_(warehouse_ids))
        
        # Filtrar por productos
        if product_ids:
            stmt = stmt.where(ProductStockMovement.product_id.in_(product_ids))
        
        # Filtrar por fechas
        # Consideramos la fecha del movimiento y también la fecha de creación del producto
        # para incluir productos creados en el rango aunque no tengan movimientos en ese rango
        if fecha_desde or fecha_hasta:
            conditions = []
            
            # Condición para movimientos dentro del rango de fechas
            if fecha_desde and fecha_hasta:
                movement_condition = and_(
                    ProductStockMovement.created_at >= datetime.combine(fecha_desde, datetime.min.time()),
                    ProductStockMovement.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
                )
            elif fecha_desde:
                movement_condition = ProductStockMovement.created_at >= datetime.combine(fecha_desde, datetime.min.time())
            elif fecha_hasta:
                movement_condition = ProductStockMovement.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
            else:
                movement_condition = None
            
            # Condición para productos creados en el rango de fechas
            if fecha_desde and fecha_hasta:
                product_created_condition = and_(
                    Product.created_at >= datetime.combine(fecha_desde, datetime.min.time()),
                    Product.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
                )
            elif fecha_desde:
                product_created_condition = Product.created_at >= datetime.combine(fecha_desde, datetime.min.time())
            elif fecha_hasta:
                product_created_condition = Product.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
            else:
                product_created_condition = None
            
            # Combinar condiciones con OR: movimientos en el rango O productos creados en el rango
            if movement_condition and product_created_condition:
                stmt = stmt.where(or_(movement_condition, product_created_condition))
            elif movement_condition:
                stmt = stmt.where(movement_condition)
            elif product_created_condition:
                stmt = stmt.where(product_created_condition)
        
        # Ordenar por fecha de creación del movimiento
        stmt = stmt.order_by(ProductStockMovement.created_at.desc())
        
        result = await self.db.execute(stmt)
        return result.all()  # List[Tuple[ProductStockMovement, Product, Warehouse]]

    async def get_kardex_report(
        self,
        company_id: int,
        warehouse_ids: Optional[List[int]] = None,
        product_ids: Optional[List[int]] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None,
    ):
        """
        Obtiene un reporte consolidado del kardex agrupado por producto y bodega.
        Calcula totales de entradas, salidas, ajustes y stock final.
        
        Args:
            company_id: ID de la empresa
            warehouse_ids: Lista opcional de IDs de bodegas. Si es None, muestra todas.
            product_ids: Lista opcional de IDs de productos. Si es None, muestra todos.
            fecha_desde: Fecha de inicio para filtrar
            fecha_hasta: Fecha de fin para filtrar
            point_emission_id: ID del punto de emisión para filtrar
        
        Returns:
            Lista de tuplas con datos agregados: (product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, Product, Warehouse)
        """
        # Construir condiciones base
        base_conditions = [ProductStockMovement.company_id == company_id]
        
        if point_emission_id:
            base_conditions.append(ProductStockMovement.point_emission_id == point_emission_id)
        
        # Filtrar por bodegas
        if warehouse_ids:
            base_conditions.append(ProductStockMovement.warehouse_id.in_(warehouse_ids))
        
        # Filtrar por productos
        if product_ids:
            base_conditions.append(ProductStockMovement.product_id.in_(product_ids))
        
        # Filtrar por fechas (solo movimientos, no productos creados)
        if fecha_desde:
            base_conditions.append(
                ProductStockMovement.created_at >= datetime.combine(fecha_desde, datetime.min.time())
            )
        if fecha_hasta:
            base_conditions.append(
                ProductStockMovement.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
            )
        
        # Consulta agregada: agrupar por producto y bodega, calcular totales
        # Usamos una subconsulta para obtener el balance_after del último movimiento
        stmt = (
            select(
                ProductStockMovement.product_id,
                ProductStockMovement.warehouse_id,
                func.coalesce(
                    func.sum(
                        case(
                            (ProductStockMovement.type == StockMovementType.INPUT, ProductStockMovement.quantity),
                            (and_(ProductStockMovement.type == StockMovementType.TRANSFER, ProductStockMovement.reference.like('TRANSFER_FROM:%')), ProductStockMovement.quantity),
                            else_=0
                        )
                    ),
                    0
                ).label("total_entradas"),
                func.coalesce(
                    func.sum(
                        case(
                            (ProductStockMovement.type == StockMovementType.OUTPUT, ProductStockMovement.quantity),
                            (and_(ProductStockMovement.type == StockMovementType.TRANSFER, ProductStockMovement.reference.like('TRANSFER_TO:%')), ProductStockMovement.quantity),
                            else_=0
                        )
                    ),
                    0
                ).label("total_salidas"),
                func.coalesce(
                    func.sum(
                        case(
                            (ProductStockMovement.type == StockMovementType.ADJUSTMENT, ProductStockMovement.quantity),
                            else_=0
                        )
                    ),
                    0
                ).label("total_ajustes"),
            )
            .where(and_(*base_conditions))
            .group_by(ProductStockMovement.product_id, ProductStockMovement.warehouse_id)
        )
        
        result = await self.db.execute(stmt)
        aggregated_data = result.all()
        
        # Obtener el balance_after del último movimiento para cada producto/bodega
        # Aplicar los mismos filtros de fecha para obtener el balance al final del período
        stock_final_map = {}
        for row in aggregated_data:
            last_movement_conditions = [
                ProductStockMovement.product_id == row.product_id,
                ProductStockMovement.warehouse_id == row.warehouse_id,
                ProductStockMovement.company_id == company_id
            ]
            if point_emission_id:
                last_movement_conditions.append(ProductStockMovement.point_emission_id == point_emission_id)
            # Aplicar filtros de fecha si existen
            if fecha_desde:
                last_movement_conditions.append(
                    ProductStockMovement.created_at >= datetime.combine(fecha_desde, datetime.min.time())
                )
            if fecha_hasta:
                last_movement_conditions.append(
                    ProductStockMovement.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
                )
            
            last_movement_stmt = (
                select(ProductStockMovement.balance_after)
                .where(and_(*last_movement_conditions))
                .order_by(ProductStockMovement.created_at.desc())
                .limit(1)
            )
            last_movement_result = await self.db.execute(last_movement_stmt)
            balance_after = last_movement_result.scalar_one_or_none()
            # Si no hay balance_after en el período, calcularlo: entradas - salidas + ajustes
            if balance_after is None:
                balance_after = Decimal(str(row.total_entradas)) - Decimal(str(row.total_salidas)) + Decimal(str(row.total_ajustes))
            stock_final_map[(row.product_id, row.warehouse_id)] = balance_after if balance_after is not None else Decimal("0")
        
        # Obtener información de productos y bodegas
        product_ids_list = list(set(row.product_id for row in aggregated_data))
        warehouse_ids_list = list(set(row.warehouse_id for row in aggregated_data if row.warehouse_id))
        
        # Cargar productos
        products_stmt = select(Product).where(
            Product.company_id == company_id,
            Product.id.in_(product_ids_list) if product_ids_list else True
        )
        products_result = await self.db.execute(products_stmt)
        products = {p.id: p for p in products_result.scalars().all()}
        
        # Cargar bodegas
        warehouses = {}
        if warehouse_ids_list:
            warehouses_stmt = select(Warehouse).where(
                Warehouse.company_id == company_id,
                Warehouse.id.in_(warehouse_ids_list)
            )
            warehouses_result = await self.db.execute(warehouses_stmt)
            warehouses = {w.id: w for w in warehouses_result.scalars().all()}
        
        # Construir resultado con información completa
        results = []
        for row in aggregated_data:
            product = products.get(row.product_id)
            warehouse = warehouses.get(row.warehouse_id) if row.warehouse_id else None
            
            if product:  # Solo incluir si el producto existe
                # Obtener stock final del último movimiento
                stock_final = stock_final_map.get((row.product_id, row.warehouse_id), Decimal("0"))
                
                results.append((
                    row.product_id,
                    row.warehouse_id,
                    Decimal(str(row.total_entradas)),
                    Decimal(str(row.total_salidas)),
                    Decimal(str(row.total_ajustes)),
                    stock_final,
                    product,
                    warehouse
                ))
        
        return results

    async def get_kardex_report_with_prices(
        self,
        company_id: int,
        warehouse_ids: Optional[List[int]] = None,
        product_ids: Optional[List[int]] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None,
    ):
        """
        Obtiene un reporte consolidado del kardex agrupado por producto y bodega con precios.
        Similar a get_kardex_report pero incluye los precios por tipo de precio.
        
        Args:
            company_id: ID de la empresa
            warehouse_ids: Lista opcional de IDs de bodegas. Si es None, muestra todas.
            product_ids: Lista opcional de IDs de productos. Si es None, muestra todos.
            fecha_desde: Fecha de inicio para filtrar
            fecha_hasta: Fecha de fin para filtrar
            point_emission_id: ID del punto de emisión para filtrar
        
        Returns:
            Lista de tuplas con datos agregados y precios: (product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse, prices_list)
        """
        # Primero obtener el reporte base
        base_results = await self.get_kardex_report(
            company_id=company_id,
            warehouse_ids=warehouse_ids,
            product_ids=product_ids,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            point_emission_id=point_emission_id
        )
        
        # Obtener todos los IDs de productos para cargar precios
        product_ids_list = list(set(row[0] for row in base_results))
        
        # Cargar todos los precios de los productos de una vez
        prices_stmt = (
            select(ProductPrice, PriceType)
            .join(PriceType, ProductPrice.price_type_id == PriceType.id)
            .where(
                ProductPrice.product_id.in_(product_ids_list) if product_ids_list else True,
                PriceType.company_id == company_id,
                PriceType.is_active == True
            )
        )
        prices_result = await self.db.execute(prices_stmt)
        prices_data = prices_result.all()
        
        # Organizar precios por product_id
        prices_by_product = {}
        for product_price, price_type in prices_data:
            if product_price.product_id not in prices_by_product:
                prices_by_product[product_price.product_id] = []
            prices_by_product[product_price.product_id].append({
                "id": price_type.id,
                "name": price_type.name,
                "price": product_price.price,
                "currency": product_price.currency
            })
        
        # Construir resultado con precios
        results = []
        for row in base_results:
            product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse = row
            prices_list = prices_by_product.get(product_id, [])
            results.append((
                product_id,
                warehouse_id,
                total_entradas,
                total_salidas,
                total_ajustes,
                stock_final,
                product,
                warehouse,
                prices_list
            ))
        
        return results

    async def get_kardex_report_with_prices_by_warehouse_name(
        self,
        company_id: int,
        warehouse_name: Optional[str] = None,
        product_ids: Optional[List[int]] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None,
    ):
        """
        Obtiene un reporte consolidado del kardex agrupado por producto y bodega con precios,
        filtrando por nombre de bodega.
        
        Args:
            company_id: ID de la empresa
            warehouse_name: Nombre de la bodega para filtrar (búsqueda parcial, case-insensitive)
            product_ids: Lista opcional de IDs de productos. Si es None, muestra todos.
            fecha_desde: Fecha de inicio para filtrar
            fecha_hasta: Fecha de fin para filtrar
            point_emission_id: ID del punto de emisión para filtrar
        
        Returns:
            Lista de tuplas con datos agregados y precios: (product_id, warehouse_id, total_entradas, total_salidas, total_ajustes, stock_final, product, warehouse, prices_list)
        """
        # Si se proporciona nombre de bodega, buscar las bodegas que coincidan
        warehouse_ids = None
        if warehouse_name:
            warehouses_stmt = select(Warehouse.id).where(
                Warehouse.company_id == company_id,
                Warehouse.name.ilike(f"%{warehouse_name}%")
            )
            warehouses_result = await self.db.execute(warehouses_stmt)
            warehouse_ids = [w.id for w in warehouses_result.scalars().all()]
            
            # Si no se encontraron bodegas con ese nombre, retornar lista vacía
            if not warehouse_ids:
                return []
        
        # Usar el método existente con los warehouse_ids encontrados
        return await self.get_kardex_report_with_prices(
            company_id=company_id,
            warehouse_ids=warehouse_ids,
            product_ids=product_ids,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            point_emission_id=point_emission_id,
        )



    async def register_adjustments_batch(self, company_id: int, batch_data, point_emission_id: Optional[int] = None):
        """
        Registra múltiples ajustes de stock en una sola transacción
        """
        results = []
        for item in batch_data.items:
            # Reutilizamos la lógica de uno en uno pero sin commit individual
            stock, warehouse_name = await self.adjust_stock_to(
                company_id=company_id,
                product_id=item.product_id,
                warehouse_id=batch_data.warehouse_id,
                new_stock=item.new_stock,
                reason=batch_data.reason,
                type_adjustment=batch_data.type_adjustment,
                observation=batch_data.observation,
                point_emission_id=point_emission_id,
                commit=False
            )
            
            # Asegurar que el objeto esté cargado
            await self.db.flush()
            await self.db.refresh(stock)
            
            results.append({
                "product_id": item.product_id,
                "warehouse_id": stock.warehouse_id,
                "warehouse_name": warehouse_name,
                "quantity": stock.quantity,
                "updated_at": stock.updated_at
            })
        
        # Commit final
        await self.db.commit()
        return results

    async def list_all_movements(
        self,
        company_id: int,
        page: int = 1,
        size: int = 10,
        warehouse_id: Optional[int] = None,
        product_id: Optional[int] = None,
        type_movement: Optional[str] = None,
        fecha_desde: Optional[date] = None,
        fecha_hasta: Optional[date] = None,
        point_emission_id: Optional[int] = None,
    ):
        offset = (page - 1) * size
        stmt = (
            select(ProductStockMovement, Product, Warehouse)
            .join(Product, ProductStockMovement.product_id == Product.id)
            .outerjoin(Warehouse, ProductStockMovement.warehouse_id == Warehouse.id)
            .where(ProductStockMovement.company_id == company_id)
        )

        if warehouse_id:
            stmt = stmt.where(ProductStockMovement.warehouse_id == warehouse_id)
        if product_id:
            stmt = stmt.where(ProductStockMovement.product_id == product_id)
        if type_movement:
            stmt = stmt.where(ProductStockMovement.type == type_movement)
        
        if fecha_desde:
            stmt = stmt.where(ProductStockMovement.created_at >= datetime.combine(fecha_desde, datetime.min.time()))
        if fecha_hasta:
            stmt = stmt.where(ProductStockMovement.created_at <= datetime.combine(fecha_hasta, datetime.max.time()))
        
        if point_emission_id:
            stmt = stmt.where(ProductStockMovement.point_emission_id == point_emission_id)
        


        stmt = stmt.order_by(ProductStockMovement.created_at.desc())
        
        # Contar total
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        stmt = stmt.offset(offset).limit(size)
        result = await self.db.execute(stmt)
        items = result.all()

        return items, total



    async def delete_stock_movement(self, company_id: int, movement_id: int) -> bool:
        """
        Elimina un movimiento de stock y revierte el cambio de inventario asociado.
        Retorna True si se eliminó exitosamente.
        """
        def _as_decimal(value) -> Decimal:
            if value is None:
                return Decimal("0")
            if isinstance(value, Decimal):
                return value
            return Decimal(str(value))

        async def _get_stock_row(product_id: int, warehouse_id: int) -> ProductStock:
            res = await self.db.execute(
                select(ProductStock).where(
                    ProductStock.product_id == product_id,
                    ProductStock.warehouse_id == warehouse_id,
                )
            )
            stock_row = res.scalar_one_or_none()
            if not stock_row:
                raise ConflictException("No existe registro de stock para revertir el movimiento en la bodega")
            return stock_row

        async def _apply_revert(mv: ProductStockMovement) -> None:
            """
            Revierte el efecto del movimiento sobre ProductStock (por bodega).
            - INPUT y ADJUSTMENT: restan quantity
            - OUTPUT: suman quantity
            """
            if not mv.warehouse_id:
                # Movimiento sin bodega asociada: no hay stock por bodega que ajustar
                return

            qty = _as_decimal(mv.quantity)
            stock_row = await _get_stock_row(mv.product_id, mv.warehouse_id)
            current = _as_decimal(stock_row.quantity)

            if mv.type in (StockMovementType.INPUT, StockMovementType.ADJUSTMENT):
                new_qty = current - qty
            elif mv.type == StockMovementType.OUTPUT:
                new_qty = current + qty
            else:
                # TRANSFER "real" (tipo TRANSFER) no debería existir en este flujo (se guarda como INPUT/OUTPUT).
                # Si aparece, lo dejamos explícito para no corromper datos.
                raise ConflictException("No se puede revertir automáticamente un movimiento de tipo TRANSFER")

            if new_qty < 0:
                raise ConflictException(
                    "No se puede eliminar este movimiento porque dejaría el stock negativo en la bodega"
                )
            stock_row.quantity = new_qty

        # 1) Obtener el movimiento
        result = await self.db.execute(
            select(ProductStockMovement).where(
                ProductStockMovement.id == movement_id,
                ProductStockMovement.company_id == company_id
            )
        )
        movement = result.scalar_one_or_none()
        if not movement:
            raise NotFoundException("Movimiento de stock no encontrado")

        # 2) Si es parte de una transferencia (según reference), localizar movimiento "pareja"
        pair_movement: Optional[ProductStockMovement] = None
        if movement.reference:
            ref = str(movement.reference)
            window_start = movement.created_at - timedelta(minutes=5)
            window_end = movement.created_at + timedelta(minutes=5)

            if ref.startswith("TRANSFER_TO:"):
                # Movimiento de salida en bodega origen
                try:
                    target_wh_id = int(ref.split("TRANSFER_TO:", 1)[1])
                except Exception:
                    target_wh_id = None

                if target_wh_id and movement.warehouse_id:
                    pair_reference = f"TRANSFER_FROM:{movement.warehouse_id}"
                    stmt = (
                        select(ProductStockMovement)
                        .where(
                            ProductStockMovement.company_id == company_id,
                            ProductStockMovement.product_id == movement.product_id,
                            ProductStockMovement.type == StockMovementType.INPUT,
                            ProductStockMovement.warehouse_id == target_wh_id,
                            ProductStockMovement.reference == pair_reference,
                            ProductStockMovement.quantity == movement.quantity,
                            ProductStockMovement.created_at.between(window_start, window_end),
                        )
                        .order_by(ProductStockMovement.created_at.desc())
                        .limit(1)
                    )
                    pair_res = await self.db.execute(stmt)
                    pair_movement = pair_res.scalar_one_or_none()

            elif ref.startswith("TRANSFER_FROM:"):
                # Movimiento de entrada en bodega destino
                try:
                    source_wh_id = int(ref.split("TRANSFER_FROM:", 1)[1])
                except Exception:
                    source_wh_id = None

                if source_wh_id and movement.warehouse_id:
                    pair_reference = f"TRANSFER_TO:{movement.warehouse_id}"
                    stmt = (
                        select(ProductStockMovement)
                        .where(
                            ProductStockMovement.company_id == company_id,
                            ProductStockMovement.product_id == movement.product_id,
                            ProductStockMovement.type == StockMovementType.OUTPUT,
                            ProductStockMovement.warehouse_id == source_wh_id,
                            ProductStockMovement.reference == pair_reference,
                            ProductStockMovement.quantity == movement.quantity,
                            ProductStockMovement.created_at.between(window_start, window_end),
                        )
                        .order_by(ProductStockMovement.created_at.desc())
                        .limit(1)
                    )
                    pair_res = await self.db.execute(stmt)
                    pair_movement = pair_res.scalar_one_or_none()

        # 3) Revertir stock por bodega
        # - Primero la pareja (si existe) y luego el movimiento principal, para validar negativos antes de borrar.
        if pair_movement:
            await _apply_revert(pair_movement)
        await _apply_revert(movement)

        # 4) Eliminar movimiento(s)
        ids_to_delete = [movement.id]
        if pair_movement and pair_movement.id != movement.id:
            ids_to_delete.append(pair_movement.id)

        await self.db.execute(
            delete(ProductStockMovement).where(
                ProductStockMovement.company_id == company_id,
                ProductStockMovement.id.in_(ids_to_delete),
            )
        )

        await self.db.commit()
        return True
    async def get_warehouse_balance_report(
        self,
        company_id: int,
        warehouse_id: int,
        start_date: date,
        end_date: date,
        point_emission_id: Optional[int] = None,
    ):
        """
        Obtiene un reporte de saldos por bodega.
        Calcula stock inicial, ingresos, egresos y stock final en un rango de fechas.
        """
        from app.models.category import Category as ProductCategoryModel
        
        # 1. Obtener todos los productos que tienen stock en esta bodega
        products_stmt = (
            select(Product, ProductCategoryModel.name.label("category_name"))
            .join(ProductStock, Product.id == ProductStock.product_id)
            .join(ProductCategoryModel, Product.category_id == ProductCategoryModel.id)
            .where(
                Product.company_id == company_id,
                ProductStock.warehouse_id == warehouse_id
            )
        )
        if point_emission_id:
            products_stmt = products_stmt.where(Product.point_emission_id == point_emission_id)
            
        products_res = await self.db.execute(products_stmt)
        products_data = products_res.all()
        
        if not products_data:
            return []

        product_ids = [p.Product.id for p in products_data]
        
        # 2. Obtener el stock inicial (balance_after del último movimiento antes de start_date)
        # Usamos una subconsulta para encontrar el ID del último movimiento anterior para cada producto
        from sqlalchemy import func, over
        
        last_move_before_stmt = (
            select(
                ProductStockMovement.product_id,
                ProductStockMovement.balance_after
            )
            .where(
                ProductStockMovement.company_id == company_id,
                ProductStockMovement.warehouse_id == warehouse_id,
                ProductStockMovement.created_at < datetime.combine(start_date, datetime.min.time())
            )
            .order_by(
                ProductStockMovement.product_id,
                ProductStockMovement.created_at.desc()
            )
            .distinct(ProductStockMovement.product_id)
        )
        
        last_move_res = await self.db.execute(last_move_before_stmt)
        initial_stocks = {row.product_id: Decimal(str(row.balance_after or 0)) for row in last_move_res}

        # 3. Sumar ingresos y egresos en el rango [start_date, end_date]
        from sqlalchemy import case, and_
        
        # Para identificar ingresos vs egresos:
        # INPUT -> Ingreso
        # OUTPUT -> Egreso
        # TRANSFER + "Transferido desde:" -> Ingreso
        # TRANSFER + "Transferido a:" -> Egreso
        # ADJUSTMENT + type_adjustment="ingreso" -> Ingreso
        # ADJUSTMENT + type_adjustment="egreso" -> Egreso
        
        movements_stmt = (
            select(
                ProductStockMovement.product_id,
                func.sum(
                    case(
                        (ProductStockMovement.type == StockMovementType.INPUT, ProductStockMovement.quantity),
                        (and_(ProductStockMovement.type == StockMovementType.TRANSFER, ProductStockMovement.reference.ilike("Transferido desde:%")), ProductStockMovement.quantity),
                        (and_(ProductStockMovement.type == StockMovementType.ADJUSTMENT, ProductStockMovement.type_adjustment.ilike("ingreso")), ProductStockMovement.quantity),
                        else_=0
                    )
                ).label("inputs"),
                func.sum(
                    case(
                        (ProductStockMovement.type == StockMovementType.OUTPUT, ProductStockMovement.quantity),
                        (and_(ProductStockMovement.type == StockMovementType.TRANSFER, ProductStockMovement.reference.ilike("Transferido a:%")), ProductStockMovement.quantity),
                        (and_(ProductStockMovement.type == StockMovementType.ADJUSTMENT, ProductStockMovement.type_adjustment.ilike("egreso")), ProductStockMovement.quantity),
                        else_=0
                    )
                ).label("outputs")
            )
            .where(
                ProductStockMovement.company_id == company_id,
                ProductStockMovement.warehouse_id == warehouse_id,
                ProductStockMovement.created_at >= datetime.combine(start_date, datetime.min.time()),
                ProductStockMovement.created_at <= datetime.combine(end_date, datetime.max.time())
            )
            .group_by(ProductStockMovement.product_id)
        )
        
        movements_res = await self.db.execute(movements_stmt)
        movements_data = {row.product_id: (Decimal(str(row.inputs or 0)), Decimal(str(row.outputs or 0))) for row in movements_res}

        # 4. Construir el resultado final
        results = []
        for p_row in products_data:
            p = p_row.Product
            cat_name = p_row.category_name
            
            initial = initial_stocks.get(p.id, Decimal("0"))
            inputs, outputs = movements_data.get(p.id, (Decimal("0"), Decimal("0")))
            final = initial + inputs - outputs
            
            results.append({
                "product_code": p.code,
                "product_name": p.name,
                "product_description": p.description,
                "category_name": cat_name,
                "initial_stock": initial,
                "inputs": inputs,
                "outputs": outputs,
                "final_stock": final
            })
            
        return results
