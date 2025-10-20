from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_active_user, require_admin, get_company_context
from app.models.user import User
from app.services.certificate_service import upload_certificate, get_certificate_metadata, get_certificate_bytes_for_signing
from app.services.company_config_service import CompanyConfigService
from app.services.crypto import encrypt_text, decrypt_text
from app.models.company_config import CompanyConfig

router = APIRouter()


@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_p12(
    file: UploadFile = File(...),
    cert_password: str = Form(..., min_length=1),
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    # db se inyecta por consistencia, aunque no se use aquí directamente
    await upload_certificate(current_user.id, company_id, file)
    # Cifrar y guardar contraseña en CompanyConfig.signature_path
    encrypted = encrypt_text(cert_password)
    service = CompanyConfigService(db)
    await service.upsert(company_id, {"signature_path": encrypted})
    return {"message": "Certificado subido exitosamente."}


@router.get("/status/{user_id}")
async def certificate_status(
    user_id: int,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    # Solo ADMIN puede consultar estados de otros usuarios
    metadata = get_certificate_metadata(user_id)
    if not metadata:
        return {"exists": False}
    # No exponer rutas públicas ni el archivo
    return {
        "exists": True,
        "user_id": metadata.get("user_id"),
        "company_id": metadata.get("company_id"),
        "uploaded_at": metadata.get("uploaded_at"),
        "filename": metadata.get("filename")
    }


@router.get("/me")
async def get_my_certificate_for_signing(
    current_user: User = Depends(get_current_active_user),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    # Recuperar bytes del certificado y la contraseña descifrada
    cert_bytes = get_certificate_bytes_for_signing(current_user.id)
    service = CompanyConfigService(db)
    cfg = await service.get_by_company(company_id)
    if not cfg or not cfg.signature_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credenciales de firma no configuradas")
    try:
        password = decrypt_text(cfg.signature_path)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="No se pudo descifrar la contraseña")

    # NUNCA devolver el .p12 ni la clave al frontend en producción.
    # Aquí devolvemos indicadores y longitudes para confirmar disponibilidad.
    return {
        "certificate_available": True,
        "certificate_size": len(cert_bytes),
        "password_available": True
    }
