from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.api.deps import get_db, get_current_user
from app.models.user import User, UserRole
from app.schemas.company import Company, CompanyCreate, CompanyUpdate, CompanySummary
from app.services.company_service import CompanyService
from app.core.exceptions import (
    CompanyNotFoundException,
    CompanyAlreadyExistsException,
    InvalidCompanyDataException,
    PermissionDeniedException
)

router = APIRouter()


@router.post("/", response_model=Company, status_code=status.HTTP_201_CREATED)
def create_company(
    company_data: CompanyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Crear una nueva empresa.
    Solo usuarios ADMIN pueden crear empresas.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden crear empresas")
    
    try:
        company = CompanyService.create_company(db, company_data)
        return company
    except CompanyAlreadyExistsException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/", response_model=List[CompanySummary])
def get_companies(
    skip: int = Query(0, ge=0, description="Número de registros a omitir"),
    limit: int = Query(100, ge=1, le=1000, description="Número máximo de registros"),
    active_only: bool = Query(True, description="Solo empresas activas"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Obtener lista de empresas.
    Los usuarios ADMIN ven todas las empresas, otros usuarios solo ven su empresa.
    """
    if current_user.role == UserRole.ADMIN:
        if active_only:
            companies = CompanyService.get_active_companies(db, skip=skip, limit=limit)
        else:
            companies = CompanyService.get_all_companies(db, skip=skip, limit=limit)
    else:
        # Usuarios no-admin solo ven su empresa
        company = CompanyService.get_company_by_id(db, current_user.company_id)
        if not company:
            raise CompanyNotFoundException("Empresa no encontrada")
        companies = [company] if (not active_only or company.is_active) else []
    
    return companies


@router.get("/{company_id}", response_model=Company)
def get_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Obtener una empresa específica por ID.
    Los usuarios no-admin solo pueden ver su propia empresa.
    """
    if current_user.role != UserRole.ADMIN and current_user.company_id != company_id:
        raise PermissionDeniedException("Solo puedes ver tu propia empresa")
    
    company = CompanyService.get_company_by_id(db, company_id)
    if not company:
        raise CompanyNotFoundException(f"Empresa con ID {company_id} no encontrada")
    
    return company


@router.get("/slug/{slug}", response_model=Company)
def get_company_by_slug(
    slug: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Obtener una empresa específica por slug.
    Los usuarios no-admin solo pueden ver su propia empresa.
    """
    company = CompanyService.get_company_by_slug(db, slug)
    if not company:
        raise CompanyNotFoundException(f"Empresa con slug '{slug}' no encontrada")
    
    if current_user.role != UserRole.ADMIN and current_user.company_id != company.id:
        raise PermissionDeniedException("Solo puedes ver tu propia empresa")
    
    return company


@router.put("/{company_id}", response_model=Company)
def update_company(
    company_id: int,
    company_data: CompanyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Actualizar una empresa.
    Los usuarios ADMIN pueden actualizar cualquier empresa.
    Los usuarios no-admin solo pueden actualizar su propia empresa.
    """
    if current_user.role != UserRole.ADMIN and current_user.company_id != company_id:
        raise PermissionDeniedException("Solo puedes actualizar tu propia empresa")
    
    try:
        company = CompanyService.update_company(db, company_id, company_data)
        return company
    except CompanyNotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except CompanyAlreadyExistsException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Eliminar una empresa (soft delete).
    Solo usuarios ADMIN pueden eliminar empresas.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden eliminar empresas")
    
    try:
        CompanyService.delete_company(db, company_id)
    except CompanyNotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/{company_id}/activate", response_model=Company)
def activate_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Activar una empresa.
    Solo usuarios ADMIN pueden activar empresas.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden activar empresas")
    
    try:
        company = CompanyService.activate_company(db, company_id)
        return company
    except CompanyNotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/{company_id}/verify", response_model=Company)
def verify_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Verificar una empresa.
    Solo usuarios ADMIN pueden verificar empresas.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden verificar empresas")
    
    try:
        company = CompanyService.verify_company(db, company_id)
        return company
    except CompanyNotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.put("/{company_id}/subscription", response_model=Company)
def update_subscription_plan(
    company_id: int,
    plan: str = Query(..., description="Plan de suscripción (basic, premium, enterprise)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Actualizar el plan de suscripción de una empresa.
    Solo usuarios ADMIN pueden actualizar planes.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden actualizar planes")
    
    try:
        company = CompanyService.update_subscription_plan(db, company_id, plan)
        return company
    except CompanyNotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidCompanyDataException as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/search/", response_model=List[CompanySummary])
def search_companies(
    q: str = Query(..., min_length=2, description="Término de búsqueda"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Buscar empresas por nombre, RUC o slug.
    Solo usuarios ADMIN pueden buscar empresas.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden buscar empresas")
    
    companies = CompanyService.search_companies(db, q)
    return companies


@router.get("/plan/{plan}", response_model=List[CompanySummary])
def get_companies_by_plan(
    plan: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Obtener empresas por plan de suscripción.
    Solo usuarios ADMIN pueden acceder a esta información.
    """
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedException("Solo los administradores pueden acceder a esta información")
    
    companies = CompanyService.get_companies_by_plan(db, plan)
    return companies
