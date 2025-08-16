from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
from app.models.company import Company
from app.schemas.company import CompanyCreate, CompanyUpdate
from app.core.exceptions import (
    CompanyNotFoundException,
    CompanyAlreadyExistsException,
    InvalidCompanyDataException
)


class CompanyService:
    
    @staticmethod
    def create_company(db: Session, company_data: CompanyCreate) -> Company:
        """Crear una nueva empresa"""
        try:
            # Verificar si ya existe una empresa con el mismo slug o RUC
            existing_company = db.query(Company).filter(
                (Company.slug == company_data.slug) | 
                (Company.ruc == company_data.ruc)
            ).first()
            
            if existing_company:
                raise CompanyAlreadyExistsException("Ya existe una empresa con este slug o RUC")
            
            db_company = Company(**company_data.dict())
            db.add(db_company)
            db.commit()
            db.refresh(db_company)
            return db_company
            
        except IntegrityError:
            db.rollback()
            raise CompanyAlreadyExistsException("Error al crear la empresa")
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error inesperado: {str(e)}")
    
    @staticmethod
    def get_company_by_id(db: Session, company_id: int) -> Optional[Company]:
        """Obtener empresa por ID"""
        return db.query(Company).filter(Company.id == company_id).first()
    
    @staticmethod
    def get_company_by_slug(db: Session, slug: str) -> Optional[Company]:
        """Obtener empresa por slug"""
        return db.query(Company).filter(Company.slug == slug).first()
    
    @staticmethod
    def get_company_by_ruc(db: Session, ruc: str) -> Optional[Company]:
        """Obtener empresa por RUC"""
        return db.query(Company).filter(Company.ruc == ruc).first()
    
    @staticmethod
    def get_all_companies(db: Session, skip: int = 0, limit: int = 100) -> List[Company]:
        """Obtener todas las empresas con paginación"""
        return db.query(Company).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_active_companies(db: Session, skip: int = 0, limit: int = 100) -> List[Company]:
        """Obtener solo empresas activas"""
        return db.query(Company).filter(Company.is_active == True).offset(skip).limit(limit).all()
    
    @staticmethod
    def update_company(db: Session, company_id: int, company_data: CompanyUpdate) -> Company:
        """Actualizar una empresa"""
        db_company = CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            update_data = company_data.dict(exclude_unset=True)
            
            # Verificar si el slug o RUC ya existe en otra empresa
            if 'slug' in update_data:
                existing = db.query(Company).filter(
                    Company.slug == update_data['slug'],
                    Company.id != company_id
                ).first()
                if existing:
                    raise CompanyAlreadyExistsException("Ya existe una empresa con este slug")
            
            if 'ruc' in update_data:
                existing = db.query(Company).filter(
                    Company.ruc == update_data['ruc'],
                    Company.id != company_id
                ).first()
                if existing:
                    raise CompanyAlreadyExistsException("Ya existe una empresa con este RUC")
            
            for field, value in update_data.items():
                setattr(db_company, field, value)
            
            db.commit()
            db.refresh(db_company)
            return db_company
            
        except IntegrityError:
            db.rollback()
            raise CompanyAlreadyExistsException("Error al actualizar la empresa")
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error inesperado: {str(e)}")
    
    @staticmethod
    def delete_company(db: Session, company_id: int) -> bool:
        """Eliminar una empresa (soft delete)"""
        db_company = CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_active = False
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error al eliminar la empresa: {str(e)}")
    
    @staticmethod
    def activate_company(db: Session, company_id: int) -> Company:
        """Activar una empresa"""
        db_company = CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_active = True
            db.commit()
            db.refresh(db_company)
            return db_company
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error al activar la empresa: {str(e)}")
    
    @staticmethod
    def verify_company(db: Session, company_id: int) -> Company:
        """Verificar una empresa"""
        db_company = CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        try:
            db_company.is_verified = True
            db.commit()
            db.refresh(db_company)
            return db_company
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error al verificar la empresa: {str(e)}")
    
    @staticmethod
    def update_subscription_plan(db: Session, company_id: int, plan: str) -> Company:
        """Actualizar el plan de suscripción de una empresa"""
        db_company = CompanyService.get_company_by_id(db, company_id)
        if not db_company:
            raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
        
        valid_plans = ["basic", "premium", "enterprise"]
        if plan not in valid_plans:
            raise InvalidCompanyDataException(f"Plan inválido. Debe ser uno de: {valid_plans}")
        
        try:
            db_company.subscription_plan = plan
            db.commit()
            db.refresh(db_company)
            return db_company
        except Exception as e:
            db.rollback()
            raise InvalidCompanyDataException(f"Error al actualizar el plan: {str(e)}")
    
    @staticmethod
    def get_companies_by_plan(db: Session, plan: str) -> List[Company]:
        """Obtener empresas por plan de suscripción"""
        return db.query(Company).filter(Company.subscription_plan == plan).all()
    
    @staticmethod
    def search_companies(db: Session, search_term: str) -> List[Company]:
        """Buscar empresas por nombre o RUC"""
        return db.query(Company).filter(
            (Company.name.ilike(f"%{search_term}%")) |
            (Company.ruc.ilike(f"%{search_term}%")) |
            (Company.slug.ilike(f"%{search_term}%"))
        ).all()
