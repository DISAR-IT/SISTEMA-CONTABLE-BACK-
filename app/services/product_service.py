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
    
    async def get_product_by_id(self, product_id: int, company_id: int) -> Optional[Product]:
        """Obtener producto por ID y empresa"""
        result = await self.db.execute(
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.id == product_id, Product.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_product_by_code(self, code: str, company_id: int) -> Optional[Product]:
        """Obtener producto por código y empresa"""
        result = await self.db.execute(
            select(Product).where(Product.code == code, Product.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_product_by_barcode(self, barcode: str, company_id: int) -> Optional[Product]:
        """Obtener producto por código de barras y empresa"""
        result = await self.db.execute(
            select(Product).where(Product.barcode == barcode, Product.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_products(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ProductSearch] = None
    ) -> tuple[List[Product], int]:
        """Obtener lista de productos con paginación filtrados por empresa"""
        query = select(Product).options(selectinload(Product.category)).where(Product.company_id == company_id)
        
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
    
    async def create_product(self, product_data: ProductCreate, company_id: int) -> Product:
        """Crear nuevo producto"""
        # Verificar código único en la empresa
        existing_product = await self.get_product_by_code(product_data.code, company_id)
        if existing_product:
            raise ConflictException("El código ya está registrado en esta empresa")
        
        # Verificar código de barras único en la empresa si se proporciona
        if product_data.barcode:
            existing_barcode = await self.get_product_by_barcode(product_data.barcode, company_id)
            if existing_barcode:
                raise ConflictException("El código de barras ya está registrado en esta empresa")
        
        # Crear producto
        product_data_dict = product_data.dict(exclude_none=True)
        product_data_dict['company_id'] = company_id
        
        # Si no se proporciona category_id, crear una categoría por defecto o usar una existente
        if not product_data_dict.get('category_id'):
            # Buscar una categoría por defecto o crear una
            from app.models.product import ProductCategory
            default_category = await self.db.execute(
                select(ProductCategory).where(
                    ProductCategory.company_id == company_id,
                    ProductCategory.name == "General"
                )
            )
            default_category = default_category.scalar_one_or_none()
            
            if not default_category:
                # Crear categoría por defecto
                default_category = ProductCategory(
                    company_id=company_id,
                    name="General",
                    description="Categoría por defecto"
                )
                self.db.add(default_category)
                await self.db.commit()
                await self.db.refresh(default_category)
            
            product_data_dict['category_id'] = default_category.id
        
        product = Product(**product_data_dict)
        
        self.db.add(product)
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
    
    async def update_product(self, product_id: int, product_data: ProductUpdate, company_id: int) -> Product:
        """Actualizar producto"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        # Verificar código único si se está actualizando
        if product_data.code and product_data.code != product.code:
            existing_product = await self.get_product_by_code(product_data.code, company_id)
            if existing_product:
                raise ConflictException("El código ya está registrado en esta empresa")
        
        # Verificar código de barras único si se está actualizando
        if product_data.barcode and product_data.barcode != product.barcode:
            existing_barcode = await self.get_product_by_barcode(product_data.barcode, company_id)
            if existing_barcode:
                raise ConflictException("El código de barras ya está registrado en esta empresa")
        
        # Actualizar campos
        update_data = product_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Product)
                .where(Product.id == product_id, Product.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(product)
        
        return product
    
    async def delete_product(self, product_id: int, company_id: int) -> bool:
        """Eliminar producto permanentemente"""
        product = await self.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        # Eliminar producto permanentemente
        await self.db.execute(
            delete(Product)
            .where(Product.id == product_id, Product.company_id == company_id)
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
        await self.db.commit()
        await self.db.refresh(product)
        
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
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
    
    async def update_stock(self, product_id: int, quantity: int, company_id: int) -> Product:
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
        await self.db.commit()
        await self.db.refresh(product)
        
        return product
