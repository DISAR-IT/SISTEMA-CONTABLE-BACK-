from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from fastapi.responses import Response
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_active_user, require_roles_or_permission
from app.models.user import User, UserRole
from app.services.bank_file_processor_service import BankFileProcessorService


router = APIRouter()


@router.post("/process")
async def procesar_archivo_bancario(
    archivo: UploadFile = File(..., description="Archivo bancario a procesar (.txt o .csv)"),
    banco: str = Form(..., description="Tipo de banco: Pacífico, Pacífico-Todo, Pacífico sin Pichincha, Pacífico Interbancario, Internacional, Internacional-Todo, BanEcuador, BanEcuador-Todo, Guayaquil, Guayaquil-Todo, Pichincha, Pichincha-1C"),
    cuota: Optional[float] = Form(None, description="Valor de cada cuota ($). Requerido para Pacífico, Internacional, BanEcuador y Guayaquil."),
    agrupar_hasta: Optional[int] = Form(None, description="Agrupar hasta ($). Requerido para Pichincha."),
    current_user: User = Depends(require_roles_or_permission([UserRole.ADMIN, UserRole.CONTADOR])),
    db: AsyncSession = Depends(get_db)
):
    """
    Procesa un archivo bancario y divide las cuotas según el banco especificado.
    
    Retorna el archivo procesado en formato .txt con codificación cp1252.
    
    Bancos soportados:
    - Pacífico, Pacífico-Todo, Pacífico sin Pichincha, Pacífico Interbancario: Requiere parámetro 'cuota'
    - Internacional, Internacional-Todo: Requiere parámetro 'cuota'
    - BanEcuador, BanEcuador-Todo: Requiere parámetro 'cuota'
    - Guayaquil, Guayaquil-Todo: Requiere parámetro 'cuota'
    - Pichincha: Requiere parámetro 'agrupar_hasta'
    - Pichincha-1C: No requiere parámetros adicionales
    """
    # Validar banco
    bancos_validos = [
        "Pacífico", "Pacífico-Todo", "Pacífico sin Pichincha", "Pacífico Interbancario",
        "Internacional", "Internacional-Todo",
        "BanEcuador", "BanEcuador-Todo",
        "Guayaquil", "Guayaquil-Todo",
        "Pichincha", "Pichincha-1C"
    ]
    
    if banco not in bancos_validos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Banco no válido. Debe ser uno de: {', '.join(bancos_validos)}"
        )
    
    # Validar extensión del archivo
    if archivo.filename:
        extension = archivo.filename.split('.')[-1].lower()
        if extension not in ['txt', 'csv']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo debe ser .txt o .csv"
            )
    
    try:
        service = BankFileProcessorService()
        resultado_bytes, nombre_salida = await service.procesar_archivo(
            archivo=archivo,
            banco=banco,
            cuota=cuota,
            agrupar_hasta=agrupar_hasta
        )
        
        # Retornar archivo como respuesta
        return Response(
            content=resultado_bytes,
            media_type="text/plain; charset=cp1252",
            headers={
                "Content-Disposition": f'attachment; filename="{nombre_salida}"'
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar el archivo: {str(e)}"
        )



