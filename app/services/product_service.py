from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.product import Product, ProductCategory
from app.schemas.product import ProductCreate, ProductUpdate, ProductSearch
from app.schemas.common import PaginationParams


class ProductService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_product_by_id(self, product_id: int) -> Optional[Product]:
        """Obtener producto por ID"""
        result = await self.db.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.id == product_id)
        )
        return result.scalar_one_or_none()
    
    async def get_product_by_code(self, code: str) -> Optional[Product]:
        """Obtener producto por código"""
        result = await self.db.execute(
            select(Product).where(Product.code == code)
        )
        return result.scalar_one_or_none()
    
    async def get_product_by_barcode(self, barcode: str) -> Optional[Product]:
        """Obtener producto por código de barras"""
        result = await self.db.execute(
            select(Product).where(Product.barcode == barcode)
        )
        return result.scalar_one_or_none()
    
    async def get_products(
        self, 
        pagination: PaginationParams,
        search_params: Optional[ProductSearch] = None
    ) -> tuple[List[Product], int]:
        """Obtener lista de productos con paginación"""
        query = select(Product).options(selectinload(Product.category))
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Product.name.ilike(search_term)) |
                    (Product.code.ilike(search_term)) |
                    (Product.barcode.ilike(search_term)) |
                    (Product.description.ilike(search_term))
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
        count_query = select(Product.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        products = result.scalars().all()
        
        return products, total
    
    async def create_product(self, product_data: ProductCreate) -> Product:
        """Crear nuevo producto"""
        # Verificar código único
        existing_product = await self.get_product_by_code(product_data.code)
        if existing_product:
            raise ConflictException("El código ya está registrado")
        
        # Verificar código de barras único si se proporciona
        if product_data.barcode:
            existing_barcode = await self.get_product_by_barcode(product_data.barcode)
            if existing_barcode:
                raise ConflictException("El código de barras ya está registrado")
        
        # Crear producto
        product = Product(**product_data.dict())
        
        self.db.add(product)
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
    
    async def update_product(self, product_id: int, product_data: ProductUpdate) -> Product:
        """Actualizar producto"""
        product = await self.get_product_by_id(product_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        # Verificar código único si se está actualizando
        if product_data.code and product_data.code != product.code:
            existing_product = await self.get_product_by_code(product_data.code)
            if existing_product:
                raise ConflictException("El código ya está registrado")
        
        # Verificar código de barras único si se está actualizando
        if product_data.barcode and product_data.barcode != product.barcode:
            existing_barcode = await self.get_product_by_barcode(product_data.barcode)
            if existing_barcode:
                raise ConflictException("El código de barras ya está registrado")
        
        # Actualizar campos
        update_data = product_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Product)
                .where(Product.id == product_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(product)
        
        return product
    
    async def delete_product(self, product_id: int) -> bool:
        """Eliminar producto (desactivar)"""
        product = await self.get_product_by_id(product_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        # Desactivar producto en lugar de eliminarlo
        await self.db.execute(
            update(Product)
            .where(Product.id == product_id)
            .values(is_active=False)
        )
        await self.db.commit()
        
        return True
    
    async def activate_product(self, product_id: int) -> Product:
        """Activar producto"""
        product = await self.get_product_by_id(product_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        await self.db.execute(
            update(Product)
            .where(Product.id == product_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
    
    async def update_stock(self, product_id: int, quantity: int) -> Product:
        """Actualizar stock de producto"""
        product = await self.get_product_by_id(product_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        new_stock = product.stock_quantity + quantity
        if new_stock < 0:
            raise ConflictException("No hay suficiente stock disponible")
        
        await self.db.execute(
            update(Product)
            .where(Product.id == product_id)
            .values(stock_quantity=new_stock)
        )
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
