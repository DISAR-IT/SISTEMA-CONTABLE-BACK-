# Retention Retry Worker (Error 70)

Este worker en segundo plano está diseñado para manejar automáticamente el error del SRI **"70 - CLAVE ACCESO EN PROCESAMIENTO"**.

Cuando el SRI devuelve este error, significa que el documento ya fue recibido pero aún no ha sido procesado completamente. Este worker busca periódicamente las retenciones en estado `REJECTED` que tengan este mensaje específico y vuelve a intentar el proceso de firma/consulta.

## Requisitos

- Acceso a la base de datos configurada en el proyecto.
- El microservicio de firma del SRI debe estar en ejecución.

## Cómo ejecutar el worker

Para iniciar el worker como un proceso independiente, ejecute el siguiente comando desde la raíz del proyecto:

```bash
python -m app.workers.retention_worker
```

## Configuración

- **Intervalo de Reintento**: Por defecto, el worker revisa la base de datos cada 60 segundos. Puede ajustar esto modificando `RETRY_INTERVAL_SECONDS` en `app/workers/retention_worker.py`.

## Lógica de funcionamiento

1. El worker se conecta a la base de datos.
2. Busca registros en la tabla `retentions` donde:
   - `status` sea `rejected`.
   - `sri_message` contenga el identificador `"70"`.
3. Para cada registro encontrado, dispara una tarea en segundo plano que llama a `sign_retention_in_background`.
4. El proceso se repite indefinidamente cada minuto.
