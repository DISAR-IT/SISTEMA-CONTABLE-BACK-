from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.price_type import PriceType, ProductPrice, ServicePrice
from app.schemas.price_type import PriceTypeCreate, PriceTypeUpdate, ProductPriceCreate, ServicePriceCreate
from app.schemas.common import PaginationParams


class PriceTypeService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_price_type_by_id(self, price_type_id: int, company_id: int) -> Optional[PriceType]:
        """Obtener tipo de precio por ID y empresa"""
        result = await self.db.execute(
            select(PriceType)
            .where(PriceType.id == price_type_id, PriceType.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_price_type_by_name(self, name: str, company_id: int) -> Optional[PriceType]:
        """Obtener tipo de precio por nombre y empresa"""
        result = await self.db.execute(
            select(PriceType)
            .where(PriceType.name == name, PriceType.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_price_types(
        self,
        company_id: int,
        pagination: PaginationParams,
        is_active: Optional[bool] = None,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[PriceType], int]:
        """Obtener lista de tipos de precios con paginación filtrados por empresa"""
        query = select(PriceType).where(PriceType.company_id == company_id)
        
        if point_emission_id:
            query = query.where(PriceType.point_emission_id == point_emission_id)
        
        if is_active is not None:
            query = query.where(PriceType.is_active == is_active)
        
        # Aplicar búsqueda de texto si existe
        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where(
                (PriceType.name.ilike(search_term)) |
                (PriceType.description.ilike(search_term))
            )
        
        # Contar total evitando cartesian product
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        # Ordenar por nombre
        query = query.order_by(PriceType.name.asc())
        
        result = await self.db.execute(query)
        price_types = result.scalars().all()
        
        return price_types, total
    
    async def create_price_type(self, price_type_data: PriceTypeCreate, company_id: int, point_emission_id: Optional[int] = None) -> PriceType:
        """Crear nuevo tipo de precio"""
        # Verificar nombre único en la empresa
        existing = await self.get_price_type_by_name(price_type_data.name, company_id)
        if existing:
            raise ConflictException("El nombre del tipo de precio ya está registrado en esta empresa")
        
        data_dict = price_type_data.model_dump()
        data_dict['company_id'] = company_id
        if point_emission_id:
            data_dict['point_emission_id'] = point_emission_id
            
        price_type = PriceType(**data_dict)
        self.db.add(price_type)
        await self.db.commit()
        await self.db.refresh(price_type)
        return price_type
    
    async def update_price_type(self, price_type_id: int, price_type_data: PriceTypeUpdate, company_id: int) -> PriceType:
        """Actualizar tipo de precio"""
        price_type = await self.get_price_type_by_id(price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        # Verificar nombre único si se está actualizando
        if price_type_data.name and price_type_data.name != price_type.name:
            existing = await self.get_price_type_by_name(price_type_data.name, company_id)
            if existing:
                raise ConflictException("El nombre del tipo de precio ya está registrado en esta empresa")
        
        # Actualizar campos
        update_data = price_type_data.model_dump(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(PriceType)
                .where(PriceType.id == price_type_id, PriceType.company_id == company_id)
                .values(**update_data)
            )
            await self.db.flush()
            await self.db.refresh(price_type)
            await self.db.commit()
        
        return price_type
    
    async def delete_price_type(self, price_type_id: int, company_id: int) -> bool:
        """Eliminar tipo de precio permanentemente"""
        price_type = await self.get_price_type_by_id(price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        await self.db.execute(
            delete(PriceType)
            .where(PriceType.id == price_type_id, PriceType.company_id == company_id)
        )
        await self.db.commit()
        
        return True
    
    async def activate_price_type(self, price_type_id: int, company_id: int) -> PriceType:
        """Activar tipo de precio"""
        price_type = await self.get_price_type_by_id(price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        await self.db.execute(
            update(PriceType)
            .where(PriceType.id == price_type_id, PriceType.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(price_type)
        
        return price_type
    
    async def deactivate_price_type(self, price_type_id: int, company_id: int) -> PriceType:
        """Desactivar tipo de precio"""
        price_type = await self.get_price_type_by_id(price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        await self.db.execute(
            update(PriceType)
            .where(PriceType.id == price_type_id, PriceType.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(price_type)
        
        return price_type
    
    async def create_product_price(self, product_id: int, price_data: ProductPriceCreate, company_id: int) -> ProductPrice:
        """Crear precio de producto"""
        from app.models.product import Product
        from app.services.product_service import ProductService
        
        # Verificar que el producto pertenece a la empresa
        product_service = ProductService(self.db)
        product = await product_service.get_product_by_id(product_id, company_id)
        if not product:
            raise NotFoundException("Producto no encontrado")
        
        # Verificar que el tipo de precio pertenece a la empresa
        price_type = await self.get_price_type_by_id(price_data.price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        # Verificar que no existe ya un precio para este producto y tipo
        result = await self.db.execute(
            select(ProductPrice)
            .where(
                ProductPrice.product_id == product_id,
                ProductPrice.price_type_id == price_data.price_type_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ConflictException("Ya existe un precio para este producto y tipo de precio")
        
        product_price = ProductPrice(
            product_id=product_id,
            **price_data.model_dump()
        )
        self.db.add(product_price)
        await self.db.commit()
        await self.db.refresh(product_price)
        
        # Cargar la relación price_type
        result = await self.db.execute(
            select(ProductPrice)
            .options(selectinload(ProductPrice.price_type))
            .where(ProductPrice.id == product_price.id)
        )
        product_price = result.scalar_one()
        return product_price
    
    async def update_product_price(self, product_price_id: int, price_data: dict, company_id: int) -> ProductPrice:
        """Actualizar precio de producto"""
        result = await self.db.execute(
            select(ProductPrice)
            .options(selectinload(ProductPrice.price_type))
            .join(ProductPrice.product)
            .where(
                ProductPrice.id == product_price_id,
                ProductPrice.product.has(company_id=company_id)
            )
        )
        product_price = result.scalar_one_or_none()
        if not product_price:
            raise NotFoundException("Precio de producto no encontrado")
        
        update_data = {k: v for k, v in price_data.items() if v is not None}
        if update_data:
            await self.db.execute(
                update(ProductPrice)
                .where(ProductPrice.id == product_price_id)
                .values(**update_data)
            )
            await self.db.flush()
            await self.db.refresh(product_price)
            await self.db.commit()
            
            # Recargar con la relación
            result = await self.db.execute(
                select(ProductPrice)
                .options(selectinload(ProductPrice.price_type))
                .where(ProductPrice.id == product_price_id)
            )
            product_price = result.scalar_one()
        
        return product_price
    
    async def create_service_price(self, service_id: int, price_data: ServicePriceCreate, company_id: int) -> ServicePrice:
        """Crear precio de servicio"""
        from app.services.service_service import ServiceService
        
        # Verificar que el servicio pertenece a la empresa
        service_service = ServiceService(self.db)
        service = await service_service.get_service_by_id(service_id, company_id)
        if not service:
            raise NotFoundException("Servicio no encontrado")
        
        # Verificar que el tipo de precio pertenece a la empresa
        price_type = await self.get_price_type_by_id(price_data.price_type_id, company_id)
        if not price_type:
            raise NotFoundException("Tipo de precio no encontrado")
        
        # Verificar que no existe ya un precio para este servicio y tipo
        result = await self.db.execute(
            select(ServicePrice)
            .where(
                ServicePrice.service_id == service_id,
                ServicePrice.price_type_id == price_data.price_type_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ConflictException("Ya existe un precio para este servicio y tipo de precio")
        
        service_price = ServicePrice(
            service_id=service_id,
            **price_data.model_dump()
        )
        self.db.add(service_price)
        await self.db.commit()
        await self.db.refresh(service_price)
        
        # Cargar la relación price_type
        result = await self.db.execute(
            select(ServicePrice)
            .options(selectinload(ServicePrice.price_type))
            .where(ServicePrice.id == service_price.id)
        )
        service_price = result.scalar_one()
        return service_price
    
    async def update_service_price(self, service_price_id: int, price_data: dict, company_id: int) -> ServicePrice:
        """Actualizar precio de servicio"""
        result = await self.db.execute(
            select(ServicePrice)
            .options(selectinload(ServicePrice.price_type))
            .join(ServicePrice.service)
            .where(
                ServicePrice.id == service_price_id,
                ServicePrice.service.has(company_id=company_id)
            )
        )
        service_price = result.scalar_one_or_none()
        if not service_price:
            raise NotFoundException("Precio de servicio no encontrado")
        
        update_data = {k: v for k, v in price_data.items() if v is not None}
        if update_data:
            await self.db.execute(
                update(ServicePrice)
                .where(ServicePrice.id == service_price_id)
                .values(**update_data)
            )
            await self.db.flush()
            await self.db.refresh(service_price)
            await self.db.commit()
            
            # Recargar con la relación
            result = await self.db.execute(
                select(ServicePrice)
                .options(selectinload(ServicePrice.price_type))
                .where(ServicePrice.id == service_price_id)
            )
            service_price = result.scalar_one()
        
        return service_price

