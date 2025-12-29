from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete

from app.core.exceptions import NotFoundException, ConflictException
from app.models.seller import Seller
from app.schemas.seller import SellerCreate, SellerUpdate, SellerSearch
from app.schemas.common import PaginationParams


class SellerService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_seller_by_id(self, seller_id: int, company_id: int) -> Optional[Seller]:
        """Obtener vendedor por ID y empresa"""
        result = await self.db.execute(
            select(Seller).where(Seller.id == seller_id, Seller.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_seller_by_identification(self, identification: str, company_id: int) -> Optional[Seller]:
        """Obtener vendedor por identificación y empresa"""
        result = await self.db.execute(
            select(Seller).where(Seller.identification == identification, Seller.company_id == company_id)
        )
        return result.scalar_one_or_none()
    
    async def get_seller_by_email(self, email: str, company_id: Optional[int] = None) -> Optional[Seller]:
        """Obtener vendedor por email (busca en el array JSON de emails)"""
        from sqlalchemy import func, cast, String
        from sqlalchemy.dialects.postgresql import JSONB, array
        
        query = select(Seller)
        
        # Filtrar por company_id si se proporciona
        if company_id:
            query = query.where(Seller.company_id == company_id)
        
        # Intentar usar búsqueda JSON nativa si es PostgreSQL
        # Para SQLite o si falla, haremos la búsqueda en Python
        try:
            # Verificar si estamos usando PostgreSQL
            from app.core.database import engine
            if engine.url.drivername == "postgresql+asyncpg":
                # PostgreSQL: usar operador @> para buscar en array JSON
                # Convertir email a lowercase para comparación
                email_lower = email.lower()
                # Buscar en el array JSON usando JSONB
                query = query.where(
                    func.lower(cast(Seller.emails, String)).contains(email_lower)
                )
            else:
                # Para SQLite u otras bases de datos, cargar todos y filtrar en Python
                pass
        except Exception:
            # Si hay algún error, continuar con búsqueda en Python
            pass
        
        result = await self.db.execute(query)
        sellers = result.scalars().all()
        
        # Filtrar en Python para asegurar compatibilidad y búsqueda case-insensitive
        email_lower = email.lower()
        for seller in sellers:
            if seller.emails and isinstance(seller.emails, list):
                # Normalizar emails para comparación (lowercase)
                seller_emails = [str(e).lower() for e in seller.emails]
                if email_lower in seller_emails:
                    return seller
        
        return None
    
    async def get_sellers(
        self, 
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[SellerSearch] = None,
        emission_point_id: Optional[int] = None
    ) -> tuple[List[Seller], int]:
        """Obtener lista de vendedores con paginación filtrados por empresa y punto de emisión opcional"""
        query = select(Seller).where(Seller.company_id == company_id)
        
        # Filtrar por punto de emisión si se proporciona
        if emission_point_id:
            query = query.where(Seller.point_emission_id == emission_point_id)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Seller.full_name.ilike(search_term)) |
                    (Seller.business_name.ilike(search_term)) |
                    (Seller.identification.ilike(search_term))
                )
            if search_params.seller_type:
                query = query.where(Seller.seller_type == search_params.seller_type)
            if search_params.is_taxpayer is not None:
                query = query.where(Seller.is_taxpayer == search_params.is_taxpayer)
            if search_params.is_active is not None:
                query = query.where(Seller.is_active == search_params.is_active)
        
        # Contar total
        count_query = select(Seller.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        sellers = result.scalars().all()
        
        return sellers, total
    
    async def create_seller(self, seller_data: SellerCreate, company_id: int, emission_point_id: Optional[int] = None) -> Seller:
        """Crear nuevo vendedor"""
        # Verificar identificación única en la empresa
        existing = await self.get_seller_by_identification(seller_data.identification, company_id)
        if existing:
            raise ConflictException("La identificación ya está registrada en esta empresa")
        
        # Crear vendedor
        seller_data_dict = seller_data.dict()
        seller_data_dict['company_id'] = company_id
        
        # Asignar punto de emisión si se proporciona
        if emission_point_id:
            seller_data_dict['point_emission_id'] = emission_point_id
            
        seller = Seller(**seller_data_dict)
        
        self.db.add(seller)
        await self.db.commit()
        await self.db.refresh(seller)
        
        return seller
    
    async def update_seller(self, seller_id: int, seller_data: SellerUpdate, company_id: int) -> Seller:
        """Actualizar vendedor"""
        seller = await self.get_seller_by_id(seller_id, company_id)
        if not seller:
            raise NotFoundException("Vendedor no encontrado")
        
        # Verificar identificación única si se está actualizando
        if seller_data.identification and seller_data.identification != seller.identification:
            existing = await self.get_seller_by_identification(seller_data.identification, company_id)
            if existing:
                raise ConflictException("La identificación ya está registrada en esta empresa")
        
        # Actualizar campos
        update_data = seller_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Seller)
                .where(Seller.id == seller_id, Seller.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(seller)
        
        return seller
    
    async def delete_seller(self, seller_id: int, company_id: int) -> bool:
        """Eliminar vendedor permanentemente"""
        seller = await self.get_seller_by_id(seller_id, company_id)
        if not seller:
            raise NotFoundException("Vendedor no encontrado")
        
        await self.db.execute(
            delete(Seller)
            .where(Seller.id == seller_id, Seller.company_id == company_id)
        )
        await self.db.commit()
        
        return True
    
    async def deactivate_seller(self, seller_id: int, company_id: int) -> Seller:
        """Desactivar vendedor"""
        seller = await self.get_seller_by_id(seller_id, company_id)
        if not seller:
            raise NotFoundException("Vendedor no encontrado")
        
        await self.db.execute(
            update(Seller)
            .where(Seller.id == seller_id, Seller.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(seller)
        
        return seller
    
    async def activate_seller(self, seller_id: int, company_id: int) -> Seller:
        """Activar vendedor"""
        seller = await self.get_seller_by_id(seller_id, company_id)
        if not seller:
            raise NotFoundException("Vendedor no encontrado")
        
        await self.db.execute(
            update(Seller)
            .where(Seller.id == seller_id, Seller.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(seller)
        
        return seller


