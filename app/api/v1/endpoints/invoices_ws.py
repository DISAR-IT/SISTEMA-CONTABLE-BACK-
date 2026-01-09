from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.invoice import Invoice, InvoiceStatus
import asyncio
import json

router = APIRouter()

@router.websocket("/ws/{invoice_id}")
async def websocket_invoice_status(
    websocket: WebSocket,
    invoice_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    WebSocket que monitorea el estado de una factura.
    Envía actualizaciones cuando cambia el estado o se completa la firma.
    Se cierra automáticamente cuando la factura es AUTHORIZED o REJECTED.
    """
    await websocket.accept()
    try:
        while True:
            # Consultar factura fresca - USANDO UNA NUEVA SESIÓN DB
            # Dependencia get_db crea una sesión generator, pero para el loop necesitamos querys frescos.
            # Sin embargo, 'db' aquí es una sesión única por request.
            # Para polling en loop, mejor hacer rollback/commit o expire_all para refrescar datos.
            # O mejor aún, dentro del loop hacer la query.
            
            # Nota: 'db' es persistente en el scope de la conexión WS.
            # Necesitamos refrescar la instancia o hacer una query nueva.
            
            # Opción A: Usar db.execute(select...) y luego db.commit() o rollback() para cerrar trx y ver cambios de otros.
            # SQLAlchemy async session con autocommit=False requiere cerrar transacción para ver cambios externos (isolation level).
            
            # Hacemos una query directa
            result = await db.execute(select(Invoice).where(Invoice.id == invoice_id))
            invoice = result.scalar_one_or_none()
            
            if not invoice:
                await websocket.send_json({"error": "Invoice not found"})
                break
            
            # Construir payload
            payload = {
                "status": invoice.status.value if hasattr(invoice.status, 'value') else str(invoice.status),
                "access_code": invoice.access_code,
                "xml_content": invoice.xml_content,
                "is_final": False
            }
            
            # Verificar si es estado final
            # Status es un Enum, comparar con valores o Enum members
            # Según modelos: AUTHORIZED='authorized', REJECTED='rejected'
            current_status = str(payload["status"]).lower()
            if current_status in [InvoiceStatus.AUTHORIZED.value, InvoiceStatus.REJECTED.value]:
                payload["is_final"] = True
                if current_status == InvoiceStatus.REJECTED.value:
                     payload["reason_error"] = invoice.reason_error
                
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
        print(f"Client disconnected from invoice {invoice_id}")
    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.close()
        except:
            pass
