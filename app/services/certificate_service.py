import os
import json
import tempfile
from datetime import datetime
from typing import Optional

from fastapi import UploadFile, HTTPException, status

from app.services.firebase import db, bucket

MAX_P12_SIZE = 5 * 1024 * 1024  # 5 MB


def _validate_p12_filename(filename: str) -> None:
    if not filename or not filename.lower().endswith(".p12"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El archivo debe tener extensión .p12")


async def _write_limited_tempfile(upload_file: UploadFile, max_size: int) -> str:
    size = 0
    try:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            while True:
                chunk = await upload_file.read(1024 * 1024)  # 1 MB
                if not chunk:
                    break
                size += len(chunk)
                if size > max_size:
                    raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                        detail="El archivo supera el tamaño máximo (5 MB)")
                tmp.write(chunk)
            return tmp.name
    finally:
        await upload_file.close()


async def upload_certificate(user_id: int, company_id: int, file: UploadFile) -> dict:
    _validate_p12_filename(file.filename)
    tmp_path = await _write_limited_tempfile(file, MAX_P12_SIZE)

    storage_path = f"certificados/{user_id}/certificado.p12"
    blob = bucket.blob(storage_path)

    try:
        blob.upload_from_filename(tmp_path, content_type="application/x-pkcs12")
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass

    # Verificar que el archivo exista en el bucket
    if not blob.exists():
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail="No se pudo confirmar la carga del certificado en Storage")

    metadata = {
        "storage_path": storage_path,
        "filename": file.filename,
        "uploaded_at": datetime.utcnow().isoformat(),
        "user_id": user_id,
        "company_id": company_id,
    }
    # Intentar guardar en Firestore; si el proyecto está en Datastore Mode, hacer fallback a Storage (metadata.json)
    try:
        db.collection("certificates").document(str(user_id)).set(metadata)
    except Exception:
        meta_blob = bucket.blob(f"certificados/{user_id}/metadata.json")
        meta_blob.upload_from_string(json.dumps(metadata), content_type="application/json")

    return metadata


def get_certificate_tempfile_for_signing(user_id: int) -> str:
    storage_path = f"certificados/{user_id}/certificado.p12"
    blob = bucket.blob(storage_path)

    if not blob.exists():
        raise FileNotFoundError("No existe certificado para este usuario")

    tmp = tempfile.NamedTemporaryFile(delete=False)
    tmp_path = tmp.name
    tmp.close()

    blob.download_to_filename(tmp_path)
    return tmp_path


def get_certificate_bytes_for_signing(user_id: int) -> bytes:
    storage_path = f"certificados/{user_id}/certificado.p12"
    blob = bucket.blob(storage_path)

    if not blob.exists():
        raise FileNotFoundError("No existe certificado para este usuario")

    return blob.download_as_bytes()


def get_certificate_metadata(user_id: int) -> Optional[dict]:
    # Primero intentar Firestore
    try:
        doc = db.collection("certificates").document(str(user_id)).get()
        if doc.exists:
            return doc.to_dict()
    except Exception:
        pass
    # Fallback: metadata en Storage
    meta_blob = bucket.blob(f"certificados/{user_id}/metadata.json")
    if meta_blob.exists():
        try:
            raw = meta_blob.download_as_bytes()
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return None
    return None
