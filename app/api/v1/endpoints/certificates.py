from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_active_user, require_admin
from app.models.user import User
from app.services.certificate_service import upload_certificate, get_certificate_metadata

router = APIRouter()


@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_p12(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    # db se inyecta por consistencia, aunque no se use aquí directamente
    await upload_certificate(current_user.id, current_user.company_id, file)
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
