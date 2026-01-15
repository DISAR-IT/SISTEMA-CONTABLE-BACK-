from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.product import Product, ProductSupplier
from app.models.supplier import Supplier
from app.schemas.product import ProductSupplierCreate, ProductSupplierUpdate
from app.schemas.common import PaginationParams


class ProductSupplierService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_product_supplier_by_id(
        self, 
        product_supplier_id: int, 
        company_id: int
    ) -> Optional[ProductSupplier]:
        """Get product supplier by ID and company"""
        result = await self.db.execute(
            select(ProductSupplier)
            .options(
                selectinload(ProductSupplier.product),
                selectinload(ProductSupplier.supplier)
            )
            .join(Product, ProductSupplier.product_id == Product.id)
            .where(
                ProductSupplier.id == product_supplier_id,
                Product.company_id == company_id
            )
        )
        return result.scalar_one_or_none()
    
    async def get_product_suppliers_by_product(
        self,
        product_id: int,
        company_id: int
    ) -> List[ProductSupplier]:
        """Get all product suppliers for a product"""
        # Verify product belongs to company
        product_result = await self.db.execute(
            select(Product).where(
                Product.id == product_id,
                Product.company_id == company_id
            )
        )
        product = product_result.scalar_one_or_none()
        if not product:
            raise NotFoundException("Product not found")
        
        result = await self.db.execute(
            select(ProductSupplier)
            .options(
                selectinload(ProductSupplier.supplier)
            )
            .where(ProductSupplier.product_id == product_id)
            .order_by(ProductSupplier.is_primary.desc(), ProductSupplier.id)
        )
        return result.scalars().all()
    
    async def get_product_suppliers(
        self,
        company_id: int,
        product_id: Optional[int] = None,
        supplier_id: Optional[int] = None,
        pagination: Optional[PaginationParams] = None
    ) -> tuple[List[ProductSupplier], int]:
        """Get list of product suppliers with optional filters"""
        query = (
            select(ProductSupplier)
            .options(
                selectinload(ProductSupplier.product),
                selectinload(ProductSupplier.supplier)
            )
            .join(Product, ProductSupplier.product_id == Product.id)
            .where(Product.company_id == company_id)
        )
        
        if product_id:
            query = query.where(ProductSupplier.product_id == product_id)
        
        if supplier_id:
            query = query.where(ProductSupplier.supplier_id == supplier_id)
        
        
        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Apply pagination if provided
        if pagination:
            query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        product_suppliers = result.scalars().all()
        
        return product_suppliers, total
    
    async def create_product_supplier(
        self,
        product_supplier_data: ProductSupplierCreate,
        company_id: int
    ) -> ProductSupplier:
        """Create new product supplier relationship"""
        # Verify product belongs to company
        product_result = await self.db.execute(
            select(Product).where(
                Product.id == product_supplier_data.product_id,
                Product.company_id == company_id
            )
        )
        product = product_result.scalar_one_or_none()
        if not product:
            raise NotFoundException("Product not found")
        
        # Verify supplier belongs to company
        supplier_result = await self.db.execute(
            select(Supplier).where(
                Supplier.id == product_supplier_data.supplier_id,
                Supplier.company_id == company_id
            )
        )
        supplier = supplier_result.scalar_one_or_none()
        if not supplier:
            raise NotFoundException("Supplier not found")
        
        # Check if relationship already exists
        existing_result = await self.db.execute(
            select(ProductSupplier).where(
                ProductSupplier.product_id == product_supplier_data.product_id,
                ProductSupplier.supplier_id == product_supplier_data.supplier_id
            )
        )
        existing = existing_result.scalar_one_or_none()
        if existing:
            raise ConflictException("Product supplier relationship already exists")
        
        # If setting as primary, unset other primary suppliers for this product
        if product_supplier_data.is_primary:
            await self.db.execute(
                update(ProductSupplier)
                .where(ProductSupplier.product_id == product_supplier_data.product_id)
                .values(is_primary=False)
            )
        
        # Create product supplier
        product_supplier = ProductSupplier(**product_supplier_data.model_dump())
        self.db.add(product_supplier)
        await self.db.commit()
        await self.db.refresh(product_supplier)
        
        # Reload with relationships
        return await self.get_product_supplier_by_id(product_supplier.id, company_id)
    
    async def update_product_supplier(
        self,
        product_supplier_id: int,
        product_supplier_data: ProductSupplierUpdate,
        company_id: int
    ) -> ProductSupplier:
        """Update product supplier relationship"""
        product_supplier = await self.get_product_supplier_by_id(product_supplier_id, company_id)
        if not product_supplier:
            raise NotFoundException("Product supplier relationship not found")
        
        update_data = product_supplier_data.model_dump(exclude_unset=True)
        
        # If updating supplier_id, verify it belongs to company
        if 'supplier_id' in update_data:
            supplier_result = await self.db.execute(
                select(Supplier).where(
                    Supplier.id == update_data['supplier_id'],
                    Supplier.company_id == company_id
                )
            )
            supplier = supplier_result.scalar_one_or_none()
            if not supplier:
                raise NotFoundException("Supplier not found")
            
            # Check if new relationship already exists
            existing_result = await self.db.execute(
                select(ProductSupplier).where(
                    ProductSupplier.product_id == product_supplier.product_id,
                    ProductSupplier.supplier_id == update_data['supplier_id'],
                    ProductSupplier.id != product_supplier_id
                )
            )
            existing = existing_result.scalar_one_or_none()
            if existing:
                raise ConflictException("Product supplier relationship already exists")
        
        # If setting as primary, unset other primary suppliers for this product
        if update_data.get('is_primary') is True:
            await self.db.execute(
                update(ProductSupplier)
                .where(
                    ProductSupplier.product_id == product_supplier.product_id,
                    ProductSupplier.id != product_supplier_id
                )
                .values(is_primary=False)
            )
        
        # Update fields
        if update_data:
            await self.db.execute(
                update(ProductSupplier)
                .where(ProductSupplier.id == product_supplier_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(product_supplier)
        
        return await self.get_product_supplier_by_id(product_supplier_id, company_id)
    
    async def delete_product_supplier(
        self,
        product_supplier_id: int,
        company_id: int
    ) -> bool:
        """Delete product supplier relationship"""
        product_supplier = await self.get_product_supplier_by_id(product_supplier_id, company_id)
        if not product_supplier:
            raise NotFoundException("Product supplier relationship not found")
        
        await self.db.execute(
            delete(ProductSupplier).where(ProductSupplier.id == product_supplier_id)
        )
        await self.db.commit()
        
        return True
