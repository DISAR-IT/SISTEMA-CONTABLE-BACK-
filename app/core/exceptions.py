from fastapi import HTTPException, status
from typing import Any, Dict, Optional


class ContBillException(HTTPException):
    """Excepción base personalizada"""
    
    def __init__(
        self,
        status_code: int,
        detail: str,
        headers: Optional[Dict[str, Any]] = None
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)


class CredentialsException(ContBillException):
    """Excepción para credenciales inválidas"""
    
    def __init__(self, detail: str = "Credenciales inválidas"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"}
        )


class PermissionDeniedException(ContBillException):
    """Excepción para permisos insuficientes"""
    
    def __init__(self, detail: str = "Permisos insuficientes"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail
        )


class NotFoundException(ContBillException):
    """Excepción para recursos no encontrados"""
    
    def __init__(self, detail: str = "Recurso no encontrado"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail
        )


class ValidationException(ContBillException):
    """Excepción para errores de validación"""
    
    def __init__(self, detail: str = "Error de validación"):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail
        )


class ConflictException(ContBillException):
    """Excepción para conflictos de datos"""
    
    def __init__(self, detail: str = "Conflicto de datos"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail
        )


class BusinessLogicException(ContBillException):
    """Excepción para errores de lógica de negocio"""
    
    def __init__(self, detail: str = "Error de lógica de negocio"):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )


# Excepciones específicas para Company
class CompanyNotFoundException(NotFoundException):
    """Excepción para empresa no encontrada"""
    
    def __init__(self, detail: str = "Empresa no encontrada"):
        super().__init__(detail=detail)


class CompanyAlreadyExistsException(ConflictException):
    """Excepción para empresa que ya existe"""
    
    def __init__(self, detail: str = "La empresa ya existe"):
        super().__init__(detail=detail)


class InvalidCompanyDataException(ValidationException):
    """Excepción para datos de empresa inválidos"""
    
    def __init__(self, detail: str = "Datos de empresa inválidos"):
        super().__init__(detail=detail)
