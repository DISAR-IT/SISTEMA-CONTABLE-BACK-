import asyncio
import json
import logging
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.retention import Retention, RetentionStatus
from app.services.retention_external_signing import sign_retention_in_background

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("retention_worker")

RETRY_INTERVAL_SECONDS = 300

async def process_retentions_with_error_70():
    """
    Worker that identifies retentions rejected with SRI error 70 
    (Clave de acceso en procesamiento) and retries signing.
    """
    logger.info("Iniciando procesamiento de retenciones con error 70...")
    
    async with AsyncSessionLocal() as db:
        try:
            # Query retentions with status REJECTED and error 70 in sri_message
            # Identifier 70 = "CLAVE ACCESO EN PROCESAMIENTO"
            query = (
                select(Retention)
                .where(
                    Retention.status == RetentionStatus.REJECTED,
                    Retention.sri_message.like('%"identificador": "70"%')
                )
            )
            
            result = await db.execute(query)
            retentions = result.scalars().all()
            
            if not retentions:
                logger.info("No se encontraron retenciones con error 70.")
                return

            logger.info(f"Encontradas {len(retentions)} retenciones para reintentar.")
            
            for retention in retentions:
                logger.info(f"Reintentando firma para retención ID: {retention.id}, Número: {retention.no_authorization}")
                # We spawn the task in background to avoid blocking the worker loop
                # and because sign_retention_in_background handles its own session
                asyncio.create_task(
                    sign_retention_in_background(
                        retention_id=retention.id,
                        company_id=retention.company_id,
                        environment="2" # Default to production, or use retention field if exists
                    )
                )
                # Small delay between spawns
                await asyncio.sleep(0.5)

        except Exception as e:
            logger.error(f"Error en el ciclo del worker: {e}")

async def main():
    """
    Main loop for the retention retry worker.
    """
    logger.info("Worker de reintento de retenciones (Error 70) iniciado.")
    while True:
        await process_retentions_with_error_70()
        logger.info(f"Esperando {RETRY_INTERVAL_SECONDS} segundos para el próximo ciclo...")
        await asyncio.sleep(RETRY_INTERVAL_SECONDS)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker detenido por el usuario.")
    except Exception as e:
        logger.critical(f"Worker falló con error fatal: {e}")
