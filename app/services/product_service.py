from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    NotFoundException,
    ConflictException,
    ValidationException,
)
from app.models.product import (
    Product,
    ProductCategory,
    ProductStockMovement,
    StockMovementType,
)
from app.models.ice_item import ICEItem
from app.schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductSearch,
    ProductCategoryUpdate,
)
from app.schemas.common import PaginationParams


class ProductService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _normalize_dict(self, data: dict) -> dict:
        """Normaliza todos los valores de tipo string en un diccionario aplicando strip()."""
        return {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items()}

    def _normalize_product_code(self, code: Optional[str]) -> Optional[str]:
        """Normaliza el código de producto para evitar errores por espacios en blanco."""
        if code is None:
            return None
        normalized = code.strip()
        if not normalized:
            return ""
        return normalized

    def _validate_product_code(self, code: str) -> str:
        """Valida y normaliza el código de producto (sin espacios en blanco)."""
        normalized = self._normalize_product_code(code) or ""
        if not normalized:
            raise ValidationException(
                "El código no puede estar vacío ni contener solo espacios en blanco"
            )
        if any(ch.isspace() for ch in normalized):
            raise ValidationException("El código no debe contener espacios en blanco")
        return normalized

    async def get_product_by_id(
        self, product_id: int, company_id: int
    ) -> Optional[Product]:
        """Obtener producto por ID y empresa"""
        from app.models.price_type import ProductPrice

        result = await self.db.execute(
            select(Product)
            .options(
                selectinload(Product.category).options(
                    selectinload(ProductCategory.cuenta_compras_iva),
                    selectinload(ProductCategory.cuenta_compras_iva_0),
                    selectinload(ProductCategory.cuenta_ventas_iva),
                    selectinload(ProductCategory.cuenta_ventas_iva_0),
                    selectinload(ProductCategory.cuenta_costo),
                ),
                selectinload(Product.prices).selectinload(ProductPrice.price_type),
            )
            .where(Product.id == product_id, Product.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_product_by_code(
        self, code: str, company_id: int
    ) -> Optional[Product]:
        """Obtener producto por código y empresa"""
        code = self._normalize_product_code(code) or ""
        if not code:
            return None
        from app.models.price_type import ProductPrice

        result = await self.db.execute(
            select(Product)
            .options(
                selectinload(Product.category).options(
                    selectinload(ProductCategory.cuenta_compras_iva),
                    selectinload(ProductCategory.cuenta_compras_iva_0),
                    selectinload(ProductCategory.cuenta_ventas_iva),
                    selectinload(ProductCategory.cuenta_ventas_iva_0),
                    selectinload(ProductCategory.cuenta_costo),
                ),
                selectinload(Product.prices).selectinload(ProductPrice.price_type),
            )
            .where(Product.code == code, Product.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_product_by_barcode(
        self, barcode: str, company_id: int
    ) -> Optional[Product]:
        """Obtener producto por código de barras y empresa"""
        result = await self.db.execute(
            select(Product).where(
                Product.barcode == barcode, Product.company_id == company_id
            )
        )
        return result.scalar_one_or_none()

    async def get_products(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ProductSearch] = None,
        point_emission_id: Optional[int] = None,
    ) -> tuple[List[Product], int]:
        """Obtener lista de productos con paginación filtrados por empresa"""
        from app.models.price_type import ProductPrice

        query = (
            select(Product)
            .options(
                selectinload(Product.category).options(
                    selectinload(ProductCategory.purchase_iva_account),
                    selectinload(ProductCategory.purchase_iva_0_account),
                    selectinload(ProductCategory.sale_iva_account),
                    selectinload(ProductCategory.sale_iva_0_account),
                    selectinload(ProductCategory.cost_account),
                ),
                selectinload(Product.prices).selectinload(ProductPrice.price_type),
            )
            .where(Product.company_id == company_id)
        )

        if point_emission_id:
            query = query.where(Product.point_emission_id == point_emission_id)

        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Product.name.ilike(search_term))
                    | (Product.code.ilike(search_term))
                    | (Product.barcode.ilike(search_term))
                    | (Product.description.ilike(search_term))
                )
            if search_params.category_id:
                query = query.where(Product.category_id == search_params.category_id)
            if search_params.is_active is not None:
                query = query.where(Product.is_active == search_params.is_active)
            if search_params.needs_restock is not None:
                if search_params.needs_restock:
                    query = query.where(Product.stock_quantity <= Product.min_stock)
                else:
                    query = query.where(Product.stock_quantity > Product.min_stock)

        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)

        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )

        result = await self.db.execute(query)
        products = result.scalars().all()

        return products, total

    async def create_product(
        self,
        product_data: ProductCreate,
        company_id: int,
        point_emission_id: Optional[int] = None,
    ) -> Product:
        """Crear nuevo producto"""
        # Crear producto
        product_data_dict = product_data.model_dump(exclude_none=True)
        product_data_dict = self._normalize_dict(product_data_dict)

        # Validar y asignar el código normalizado
        normalized_code = self._validate_product_code(product_data_dict.get("code", ""))
        product_data_dict["code"] = normalized_code

        # Verificar código único en la empresa
        existing_product = await self.get_product_by_code(normalized_code, company_id)
        if existing_product:
            raise ConflictException("El código ya está registrado en esta empresa")

        # Verificar código de barras único en la empresa si se proporciona
        if product_data_dict.get("barcode"):
            existing_barcode = await self.get_product_by_barcode(
                product_data_dict["barcode"], company_id
            )
            if existing_barcode:
                raise ConflictException(
                    "El código de barras ya está registrado en esta empresa"
                )

        # Validar ice_item_id si viene provisto
        if product_data_dict.get("ice_item_id") is not None:
            result = await self.db.execute(
                select(ICEItem).where(ICEItem.id == product_data_dict["ice_item_id"])
            )
            ice_item = result.scalar_one_or_none()
            if not ice_item:
                raise NotFoundException("ICE Item no encontrado")

        product_data_dict["company_id"] = company_id
        product_data_dict["point_emission_id"] = point_emission_id

        # Si no se proporciona category_id, buscar una categoría existente
        if not product_data_dict.get("category_id"):
            # Buscar una categoría existente
            from app.models.product import ProductCategory

            result = await self.db.execute(
                select(ProductCategory)
                .where(ProductCategory.company_id == company_id)
                .limit(1)
            )
            default_category = result.scalar_one_or_none()

            if not default_category:
                raise ConflictException(
                    "No hay categorías disponibles. Debe crear una categoría primero o especificar category_id."
                )

            product_data_dict["category_id"] = default_category.id

        # Crear el producto
        product = Product(**product_data_dict)
        self.db.add(product)
        await self.db.commit()

        # Obtener el producto creado con sus relaciones
        created_product = await self.get_product_by_id(product.id, company_id)
        return created_product

    async def update_product(
        self, product_id: int, product_data: ProductUpdate, company_id: int
    ) -> Product:
        """Actualizar producto"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        # Actualizar campos
        update_data = product_data.model_dump(exclude_unset=True)
        update_data = self._normalize_dict(update_data)

        # Verificar código único si se está actualizando
        if "code" in update_data:
            normalized_code = self._validate_product_code(update_data["code"])
            update_data["code"] = normalized_code
            if normalized_code != product.code:
                existing_product = await self.get_product_by_code(
                    normalized_code, company_id
                )
                if existing_product:
                    raise ConflictException(
                        "El código ya está registrado en esta empresa"
                    )

        # Verificar código de barras único si se está actualizando
        if update_data.get("barcode") and update_data["barcode"] != product.barcode:
            existing_barcode = await self.get_product_by_barcode(
                update_data["barcode"], company_id
            )
            if existing_barcode:
                raise ConflictException(
                    "El código de barras ya está registrado en esta empresa"
                )

        # Validar ice_item_id si viene provisto en la actualización
        if update_data.get("ice_item_id") is not None:
            result = await self.db.execute(
                select(ICEItem).where(ICEItem.id == update_data["ice_item_id"])
            )
            ice_item = result.scalar_one_or_none()
            if not ice_item:
                raise NotFoundException("ICE Item no encontrado")
        if update_data:
            await self.db.execute(
                update(Product)
                .where(Product.id == product_id, Product.company_id == company_id)
                .values(**update_data)
            )
            await self.db.flush()
            await self.db.refresh(product)
            await self.db.commit()

        return product

    async def delete_product(self, product_id: int, company_id: int) -> bool:
        """Eliminar producto permanentemente y sus relaciones en cascada"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        # Importar modelos necesarios para eliminación en cascada
        from app.models.product import ProductStockMovement
        from app.models.product_stock import ProductStock
        from app.models.price_type import ProductPrice
        from app.models.invoice import InvoiceItem
        from app.models.sales_note import SalesNoteItem

        # Eliminar Movimientos de Stock
        await self.db.execute(
            delete(ProductStockMovement).where(
                ProductStockMovement.product_id == product_id,
                ProductStockMovement.company_id == company_id,
            )
        )

        # Eliminar Stocks (Inventario por bodega)
        await self.db.execute(
            delete(ProductStock).where(ProductStock.product_id == product_id)
        )

        # Eliminar Precios
        await self.db.execute(
            delete(ProductPrice).where(ProductPrice.product_id == product_id)
        )

        # Eliminar Items de Notas de Venta
        await self.db.execute(
            delete(SalesNoteItem).where(SalesNoteItem.product_id == product_id)
        )

        # Eliminar Items de Facturas
        await self.db.execute(
            delete(InvoiceItem).where(InvoiceItem.product_id == product_id)
        )

        # Eliminar Product Suppliers
        from app.models.product import ProductSupplier

        await self.db.execute(
            delete(ProductSupplier).where(ProductSupplier.product_id == product_id)
        )

        # Eliminar producto permanentemente
        await self.db.execute(
            delete(Product).where(
                Product.id == product_id, Product.company_id == company_id
            )
        )
        await self.db.commit()

        return True

    async def deactivate_product(self, product_id: int, company_id: int) -> Product:
        """Desactivar producto"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        await self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.flush()
        await self.db.refresh(product)
        await self.db.commit()

        return product

    async def activate_product(self, product_id: int, company_id: int) -> Product:
        """Activar producto"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        await self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.flush()
        await self.db.refresh(product)
        await self.db.commit()

        return product

    async def update_stock(
        self, product_id: int, quantity: int, company_id: int
    ) -> Product:
        """Actualizar stock de producto"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        new_stock = product.stock_quantity + quantity
        if new_stock < 0:
            raise ConflictException("No hay suficiente stock disponible")

        await self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
            .values(stock_quantity=new_stock)
        )
        await self.db.flush()
        await self.db.refresh(product)
        await self.db.commit()

        return product

    async def create_stock_movement(
        self,
        company_id: int,
        product_id: int,
        movement_type: StockMovementType,
        quantity: int,
        reference: Optional[str] = None,
        note: Optional[str] = None,
    ) -> Product:
        """Crear movimiento de stock y ajustar inventario en una transacción."""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        if quantity <= 0:
            raise ConflictException("La cantidad debe ser mayor a 0")

        delta = quantity if movement_type == StockMovementType.INPUT else -quantity
        new_stock = product.stock_quantity + delta
        if new_stock < 0:
            raise ConflictException("No hay suficiente stock disponible")

        movement = ProductStockMovement(
            company_id=company_id,
            product_id=product_id,
            type=movement_type,
            quantity=quantity,
            reference=reference,
            note=note,
        )
        self.db.add(movement)

        await self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
            .values(stock_quantity=new_stock)
        )

        await self.db.commit()
        await self.db.refresh(product)
        return product

    async def list_stock_movements(
        self, company_id: int, product_id: int
    ) -> List[ProductStockMovement]:
        """Listar movimientos de stock de un producto."""
        result = await self.db.execute(
            select(ProductStockMovement)
            .where(
                ProductStockMovement.company_id == company_id,
                ProductStockMovement.product_id == product_id,
            )
            .order_by(ProductStockMovement.id.desc())
        )
        return result.scalars().all()

    async def adjust_stock(
        self,
        company_id: int,
        product_id: int,
        new_stock: int,
        reason: Optional[str] = None,
    ) -> Product:
        """Aplicar un ajuste de inventario estableciendo el stock a new_stock.

        - Crea un movimiento con type=ADJUSTMENT y quantity=abs(diferencia)
        - Si diferencia > 0, representa corrección hacia entrada; si < 0, hacia salida
        - Actualiza el stock del producto a new_stock

        Casos de uso:
        - Ajuste por diferencia física
        - Corrección por error humano
        - Pérdida o sobrante detectado en auditoría
        """
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")

        if new_stock < 0:
            raise ConflictException("El nuevo stock no puede ser negativo")

        current = product.stock_quantity
        diff = int(new_stock) - int(current)

        # Registrar movimiento solo si hay diferencia
        if diff != 0:
            movement = ProductStockMovement(
                company_id=company_id,
                product_id=product_id,
                type=StockMovementType.ADJUSTMENT,
                quantity=abs(diff),
                reference=None,
                note=reason,
            )
            self.db.add(movement)

        # Actualizar stock al nuevo valor
        await self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
            .values(stock_quantity=new_stock)
        )

        await self.db.flush()
        await self.db.refresh(product)
        await self.db.commit()

        return product

    async def update_product_category(
        self, category_id: int, category_data: ProductCategoryUpdate, company_id: int
    ):
        """Actualizar categoría de producto"""
        from app.models.product import ProductCategory

        # Buscar la categoría
        result = await self.db.execute(
            select(ProductCategory).where(
                ProductCategory.id == category_id,
                ProductCategory.company_id == company_id,
            )
        )
        category = result.scalar_one_or_none()

        if not category:
            raise NotFoundException("Categoría no encontrada")

        update_data = category_data.model_dump(exclude_unset=True)

        if update_data:
            await self.db.execute(
                update(ProductCategory)
                .where(ProductCategory.id == category_id)
                .values(**update_data)
            )
            await self.db.commit()

            # Recargar con relaciones para la respuesta
            result = await self.db.execute(
                select(ProductCategory)
                .options(
                    selectinload(ProductCategory.purchase_iva_account),
                    selectinload(ProductCategory.purchase_iva_0_account),
                    selectinload(ProductCategory.sale_iva_account),
                    selectinload(ProductCategory.sale_iva_0_account),
                    selectinload(ProductCategory.cost_account),
                )
                .where(ProductCategory.id == category_id)
            )
            category = result.scalar_one()

        return category

    async def delete_product_category(self, category_id: int, company_id: int):
        """Eliminar categoría de producto"""
        from app.models.product import ProductCategory

        # Buscar la categoría
        result = await self.db.execute(
            select(ProductCategory).where(
                ProductCategory.id == category_id,
                ProductCategory.company_id == company_id,
            )
        )
        category = result.scalar_one_or_none()

        if not category:
            raise NotFoundException("Categoría no encontrada")

        # Verificar si hay productos asociados
        products_result = await self.db.execute(
            select(Product).where(Product.category_id == category_id)
        )
        if products_result.first():
            raise ConflictException(
                "No se puede eliminar la categoría porque tiene productos asociados"
            )

        await self.db.execute(
            delete(ProductCategory).where(ProductCategory.id == category_id)
        )
        await self.db.commit()
        return True
