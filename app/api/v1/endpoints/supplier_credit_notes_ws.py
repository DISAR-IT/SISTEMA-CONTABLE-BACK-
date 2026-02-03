from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.supplier_credit_note import SupplierCreditNote
from app.models.invoice import InvoiceStatus
import asyncio
import json

router = APIRouter()

@router.websocket("/ws/{credit_note_id}")
async def websocket_supplier_credit_note_status(
    websocket: WebSocket,
    credit_note_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    WebSocket que monitorea el estado de una nota de crédito de proveedor.
    Envía actualizaciones cuando cambia el estado o se completa la firma.
    Se cierra automáticamente cuando la nota es AUTHORIZED, REJECTED o CANCELLED.
    """
    await websocket.accept()
    try:
        while True:
            # Consultar nota fresca
            # Usamos db.execute directo en esta sesión dedicada del WS
            result = await db.execute(select(SupplierCreditNote).where(SupplierCreditNote.id == credit_note_id))
            credit_note = result.scalar_one_or_none()
            
            if not credit_note:
                await websocket.send_json({"error": "Supplier Credit Note not found"})
                break
            
            # Construir payload
            status_value = credit_note.status.value if hasattr(credit_note.status, 'value') else str(credit_note.status)
            
            payload = {
                "status": status_value,
                "access_code": credit_note.access_code,
                "xml_content": credit_note.xml_content,
                "is_final": False
            }
            
            # Verificar si es estado final
            current_status = str(status_value).lower()
            if current_status in [InvoiceStatus.AUTHORIZED.value, InvoiceStatus.REJECTED.value, InvoiceStatus.CANCELLED.value]:
                payload["is_final"] = True
                if current_status == InvoiceStatus.REJECTED.value:
                     payload["sri_message"] = credit_note.sri_message
                
                await websocket.send_json(payload)
                # Cerrar conexión pues ya terminó el proceso
                await websocket.close()
                break
            
            # Enviar estado actual
            await websocket.send_json(payload)
            
            # Esperar antes de la sig vuelta
            await asyncio.sleep(3)
            
            # Refrescar sesión para ver cambios de otros procesos
            db.expire_all()
            
    except WebSocketDisconnect:
        print(f"Client disconnected from supplier credit note {credit_note_id}")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass
