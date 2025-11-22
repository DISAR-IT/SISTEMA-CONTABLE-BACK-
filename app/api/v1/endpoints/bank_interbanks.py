from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_admin, get_current_active_user
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.bank_interbank import (
    BankInterbankCreate,
    BankInterbankUpdate,
    BankInterbankResponse
)
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.bank_interbank_service import BankInterbankService

router = APIRouter()


@router.post("/", response_model=DataResponse[BankInterbankResponse])
async def create_bank_interbank(
    data: BankInterbankCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Crear un nuevo bank interbank"""
    service = BankInterbankService(db)
    try:
        interbank = await service.create(data)
        # Preparar respuesta con nombre del banco
        response_data = BankInterbankResponse.model_validate(interbank)
        if interbank.bank:
            response_data.bank_name = interbank.bank.name
        return DataResponse(
            data=response_data,
            message="Bank interbank creado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al crear bank interbank: {str(e)}"
        )


@router.put("/{interbank_id}", response_model=DataResponse[BankInterbankResponse])
async def update_bank_interbank(
    interbank_id: str = Path(..., description="ID del bank interbank"),
    data: BankInterbankUpdate = ...,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar bank interbank (solo nombre, código BCE y estado)"""
    service = BankInterbankService(db)
    try:
        interbank = await service.update(interbank_id, data)
        # Preparar respuesta con nombre del banco
        response_data = BankInterbankResponse.model_validate(interbank)
        if interbank.bank:
            response_data.bank_name = interbank.bank.name
        return DataResponse(
            data=response_data,
            message="Bank interbank actualizado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al actualizar bank interbank: {str(e)}"
        )


@router.delete("/{interbank_id}", response_model=DataResponse[bool])
async def delete_bank_interbank(
    interbank_id: str = Path(..., description="ID del bank interbank"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar bank interbank.
    
    No se puede eliminar si hay cuentas bancarias de clientes asociadas.
    """
    service = BankInterbankService(db)
    try:
        await service.delete(interbank_id)
        return DataResponse(
            data=True,
            message="Bank interbank eliminado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ConflictException as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error al eliminar bank interbank: {str(e)}"
        )


@router.get("/{interbank_id}", response_model=DataResponse[BankInterbankResponse])
async def get_bank_interbank(
    interbank_id: str = Path(..., description="ID del bank interbank"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Obtener un bank interbank por ID"""
    service = BankInterbankService(db)
    interbank = await service.get_by_id(interbank_id)
    
    if not interbank:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bank interbank no encontrado"
        )
    
    # Preparar respuesta con nombre del banco
    response_data = BankInterbankResponse.model_validate(interbank)
    if interbank.bank:
        response_data.bank_name = interbank.bank.name
    
    return DataResponse(
        data=response_data,
        message="Bank interbank obtenido"
    )


@router.get("/", response_model=ListResponse[BankInterbankResponse])
async def list_bank_interbanks(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    bank_id: Optional[str] = Query(None, description="Filtrar por ID de banco"),
    only_active: Optional[bool] = Query(None, description="Filtrar solo activos"),
    search: Optional[str] = Query(None, description="Buscar por nombre o código BCE"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Listar bank interbanks con filtros opcionales"""
    pagination = PaginationParams(page=page, size=size, search=search)
    service = BankInterbankService(db)
    
    if bank_id:
        # Si se filtra por bank_id, usar list_by_bank
        items, total = await service.list_by_bank(bank_id, pagination, only_active)
    else:
        # Listar todos con filtros
        items, total = await service.list_all(pagination, bank_id, only_active, search)
    
    pages = (total + size - 1) // size
    
    # Preparar respuestas con nombre del banco
    responses = []
    for item in items:
        response_data = BankInterbankResponse.model_validate(item)
        if item.bank:
            response_data.bank_name = item.bank.name
        responses.append(response_data)
    
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message="Lista de bank interbanks obtenida"
    )


@router.get("/bank/{bank_id}", response_model=ListResponse[BankInterbankResponse])
async def list_bank_interbanks_by_bank(
    bank_id: str = Path(..., description="ID del banco"),
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de página"),
    only_active: Optional[bool] = Query(None, description="Filtrar solo activos"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Listar todos los bank interbanks de un banco específico"""
    pagination = PaginationParams(page=page, size=size)
    service = BankInterbankService(db)
    items, total = await service.list_by_bank(bank_id, pagination, only_active)
    
    pages = (total + size - 1) // size
    
    # Preparar respuestas con nombre del banco
    responses = []
    for item in items:
        response_data = BankInterbankResponse.model_validate(item)
        if item.bank:
            response_data.bank_name = item.bank.name
        responses.append(response_data)
    
    return ListResponse(
        data=responses,
        total=total,
        page=page,
        size=size,
        pages=pages,
        message=f"Lista de bank interbanks del banco obtenida"
    )
