from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.retention import Retention, RetentionStatus
import asyncio
import json

router = APIRouter()

@router.websocket("/ws/{retention_id}")
async def websocket_retention_status(
    websocket: WebSocket,
    retention_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    WebSocket que monitorea el estado de una retención.
    Envía actualizaciones cuando cambia el estado o se completa la firma.
    Se cierra automáticamente cuando la retención es AUTHORIZED o REJECTED.
    """
    await websocket.accept()
    try:
        while True:
            # Consultar retención fresca
            result = await db.execute(select(Retention).where(Retention.id == retention_id))
            retention = result.scalar_one_or_none()
            
            if not retention:
                await websocket.send_json({"error": "Retention not found"})
                break
            
            # Construir payload
            payload = {
                "status": retention.status.value if hasattr(retention.status, 'value') else str(retention.status),
                "access_code": retention.access_code,
                "no_authorization": retention.no_authorization,
                "xml_content": retention.xml_content,
                "sri_message": retention.sri_message,
                "is_final": False
            }
            
            current_status = str(payload["status"]).lower()
            if current_status in [RetentionStatus.AUTHORIZED.value, RetentionStatus.REJECTED.value]:
                payload["is_final"] = True
                await websocket.send_json(payload)
                await websocket.close()
                break
            
            # Enviar estado actual
            await websocket.send_json(payload)
            
            # Esperar antes de la sig vuelta
            await asyncio.sleep(3)
            
            # Refrescar sesión
            db.expire_all()
            
    except WebSocketDisconnect:
        print(f"Client disconnected from retention {retention_id}")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass
