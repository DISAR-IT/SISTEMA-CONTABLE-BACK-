from typing import Optional
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings


def _get_fernet() -> Fernet:
    if not settings.SECRET_CERT_KEY:
        raise RuntimeError("SECRET_CERT_KEY no configurada")
    try:
        key_bytes = settings.SECRET_CERT_KEY.encode()
        return Fernet(key_bytes)
    except Exception as exc:
        raise RuntimeError("SECRET_CERT_KEY inválida. Debe ser una clave Fernet base64 url-safe.") from exc


def encrypt_text(plain_text: str) -> str:
    f = _get_fernet()
    token = f.encrypt(plain_text.encode())
    return token.decode()


def decrypt_text(token_text: str) -> str:
    f = _get_fernet()
    try:
        plain = f.decrypt(token_text.encode())
        return plain.decode()
    except InvalidToken as exc:
        raise RuntimeError("No se pudo descifrar la contraseña del certificado") from exc
