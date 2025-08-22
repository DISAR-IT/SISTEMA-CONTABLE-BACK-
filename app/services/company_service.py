from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.company import Company
from app.schemas.company import CompanyCreate, CompanyUpdate
from app.core.exceptions import (
    CompanyNotFoundException,
    CompanyAlreadyExistsException,
    InvalidCompanyDataException
)


class CompanyService:
    @staticmethod
    async def create_company(db: AsyncSession, company_data: CompanyCreate) -> Company:
        """Crear una nueva empresa"""
        try:
            # Verificar si ya existe una empresa con el mismo slug o RUC
            result = await db.execute(
                select(Company).where((Company.slug == company_data.slug) | (Company.ruc == company_data.ruc))
            )
            existing_company = result.scalar_one_or_none()
            if existing_company:
                raise CompanyAlreadyExistsException("Ya existe una empresa con este slug o RUC")
            
            db_company = Company(**company_data.dict())
            db.add(db_company)
            await db.commit()
            await db.refresh(db_company)
            return db_company
        except IntegrityError:
            await db.rollback()
            raise CompanyAlreadyExistsException("Error al crear la empresa")
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error inesperado: {str(e)}")
    
    @staticmethod
    async def get_company_by_id(db: AsyncSession, company_id: int) -> Optional[Company]:
        """Obtener empresa por ID"""
        result = await db.execute(select(Company).where(Company.id == company_id))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_company_by_slug(db: AsyncSession, slug: str) -> Optional[Company]:
        """Obtener empresa por slug"""
        result = await db.execute(select(Company).where(Company.slug == slug))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_company_by_ruc(db: AsyncSession, ruc: str) -> Optional[Company]:
        """Obtener empresa por RUC"""
        result = await db.execute(select(Company).where(Company.ruc == ruc))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_all_companies(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Company]:
        """Obtener todas las empresas con paginación"""
        result = await db.execute(select(Company).offset(skip).limit(limit))
        return result.scalars().all()
    
    @staticmethod
    async def get_active_companies(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Company]:
        """Obtener solo empresas activas"""
        result = await db.execute(
            select(Company).where(Company.is_active == True).offset(skip).limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def update_company(db: AsyncSession, company_id: int, company_data: CompanyUpdate) -> Company:
        """Actualizar una empresa"""
        db_company = await CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            update_data = company_data.dict(exclude_unset=True)
            
            # Verificar si el slug o RUC ya existe en otra empresa
            if 'slug' in update_data:
                result = await db.execute(
                    select(Company).where(Company.slug == update_data['slug'], Company.id != company_id)
                )
                if result.scalar_one_or_none():
                    raise CompanyAlreadyExistsException("Ya existe una empresa con este slug")
            
            if 'ruc' in update_data:
                result = await db.execute(
                    select(Company).where(Company.ruc == update_data['ruc'], Company.id != company_id)
                )
                if result.scalar_one_or_none():
                    raise CompanyAlreadyExistsException("Ya existe una empresa con este RUC")
            
            for field, value in update_data.items():
                setattr(db_company, field, value)
            
            await db.commit()
            await db.refresh(db_company)
            return db_company
        except IntegrityError:
            await db.rollback()
            raise CompanyAlreadyExistsException("Error al actualizar la empresa")
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error inesperado: {str(e)}")
    
    @staticmethod
    async def delete_company(db: AsyncSession, company_id: int) -> bool:
        """Eliminar una empresa (soft delete)"""
        db_company = await CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_active = False
            await db.commit()
            return True
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error al eliminar la empresa: {str(e)}")
    
    @staticmethod
    async def activate_company(db: AsyncSession, company_id: int) -> Company:
        """Activar una empresa"""
        db_company = await CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_active = True
            await db.commit()
            await db.refresh(db_company)
            return db_company
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error al activar la empresa: {str(e)}")
    
    @staticmethod
    async def verify_company(db: AsyncSession, company_id: int) -> Company:
        """Verificar una empresa"""
        db_company = await CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_verified = True
            await db.commit()
            await db.refresh(db_company)
            return db_company
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error al verificar la empresa: {str(e)}")
    
    @staticmethod
    async def update_subscription_plan(db: AsyncSession, company_id: int, plan: str) -> Company:
        """Actualizar el plan de suscripción de una empresa"""
        db_company = await CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        valid_plans = ["basic", "premium", "enterprise"]
        if plan not in valid_plans:
            raise InvalidCompanyDataException(f"Plan inválido. Debe ser uno de: {valid_plans}")
        
        try:
            db_company.subscription_plan = plan
            await db.commit()
            await db.refresh(db_company)
            return db_company
        except Exception as e:
            await db.rollback()
            raise InvalidCompanyDataException(f"Error al actualizar el plan: {str(e)}")
    
    @staticmethod
    async def get_companies_by_plan(db: AsyncSession, plan: str) -> List[Company]:
        """Obtener empresas por plan de suscripción"""
        result = await db.execute(select(Company).where(Company.subscription_plan == plan))
        return result.scalars().all()
    
    @staticmethod
    async def search_companies(db: AsyncSession, search_term: str) -> List[Company]:
        """Buscar empresas por nombre o RUC"""
        result = await db.execute(
            select(Company).where(
                (Company.name.ilike(f"%{search_term}%")) |
                (Company.ruc.ilike(f"%{search_term}%")) |
                (Company.slug.ilike(f"%{search_term}%"))
            )
        )
        return result.scalars().all()
