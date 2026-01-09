from datetime import datetime, timedelta
from typing import Optional, Union
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import settings
from app.models.user import User

# Configuración de encriptación de contraseñas
pwd_context = CryptContext(
    schemes=["bcrypt_sha256", "bcrypt"],
    deprecated="auto",
    bcrypt__truncate_error=False
)

def _truncate_to_72_bytes(password: str) -> str:
    """Trunca una contraseña a 72 bytes (límite de bcrypt) respetando UTF-8."""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) <= 72:
        return password
    return password_bytes[:72].decode("utf-8", errors="ignore")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verificar contraseña"""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError as exc:
        # Maneja: "password cannot be longer than 72 bytes..."
        message = str(exc).lower()
        if "password cannot be longer than 72 bytes" in message:
            truncated = _truncate_to_72_bytes(plain_password)
            return pwd_context.verify(truncated, hashed_password)
        raise


def get_password_hash(password: str) -> str:
    """Generar hash de contraseña"""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Crear token de acceso JWT"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict) -> str:
    """Crear token de refresco JWT"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """Verificar token JWT"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


def is_valid_ecuadorian_id(cedula: str) -> bool:
    """
    Validar cédula ecuatoriana usando el algoritmo de validación oficial.
    Para desarrollo, aceptamos cualquier cédula de 10 dígitos.
    """
    if len(cedula) != 10 or not cedula.isdigit():
        return False
    
    # Para desarrollo, aceptamos cualquier cédula de 10 dígitos
    # En producción, implementar el algoritmo completo de validación
    return True


def is_valid_ecuadorian_ruc(ruc: str) -> bool:
    """
    Validar RUC ecuatoriano.
    Para desarrollo, aceptamos cualquier RUC de 13 dígitos.
    """
    if len(ruc) != 13 or not ruc.isdigit():
        return False
    
    # Para desarrollo, aceptamos cualquier RUC de 13 dígitos
    # En producción, implementar el algoritmo completo de validación
    return True


def get_current_user_from_token(token: str) -> Optional[dict]:
    """Obtener información del usuario desde el token"""
    payload = verify_token(token)
    if payload is None:
        return None
    
    user_id: int = payload.get("sub")
    if user_id is None:
        return None
    
    return {
        "user_id": user_id,
        "email": payload.get("email"),
        "role": payload.get("role")
    }
