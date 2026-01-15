from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.credit_note import CreditNote
from app.models.invoice import InvoiceStatus
import asyncio
import json

router = APIRouter()

@router.websocket("/ws/{credit_note_id}")
async def websocket_credit_note_status(
    websocket: WebSocket,
    credit_note_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    WebSocket que monitorea el estado de una nota de crédito.
    Envía actualizaciones cuando cambia el estado o se completa la firma.
    Se cierra automáticamente cuando la nota de crédito es AUTHORIZED o REJECTED.
    """
    await websocket.accept()
    try:
        while True:
            # Consultar nota de crédito fresca
            result = await db.execute(select(CreditNote).where(CreditNote.id == credit_note_id))
            credit_note = result.scalar_one_or_none()
            
            if not credit_note:
                await websocket.send_json({"error": "Credit note not found"})
                break
            
            # Construir payload
            payload = {
                "status": credit_note.status.value if hasattr(credit_note.status, 'value') else str(credit_note.status),
                "access_code": credit_note.access_code,
                "credit_note_number": credit_note.credit_note_number,
                "xml_content": credit_note.xml_content,
                "sri_message": credit_note.sri_message,
                "notes": credit_note.notes,
                "is_final": False
            }
            
            current_status = str(payload["status"]).lower()
            if current_status in [InvoiceStatus.AUTHORIZED.value, InvoiceStatus.REJECTED.value]:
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
        print(f"Client disconnected from credit note {credit_note_id}")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass
