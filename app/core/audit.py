from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.inspection import inspect
from app.models.audit_log import AuditLog


def get_state(obj):
    """Convierte un objeto SQLAlchemy a dict."""
    state = {}
    for c in obj.__table__.columns:
        try:
            value = getattr(obj, c.key)
            # Serializar tipos especiales
            if hasattr(value, 'isoformat'):  # datetime, date
                value = value.isoformat()
            elif hasattr(value, '__dict__'):  # Enums u otros objetos
                value = str(value)
            state[c.key] = value
        except Exception:
            # Si hay error obteniendo el valor, lo saltamos
            pass
    return state


def save_audit(session: Session, action: str, target):
    """Guarda un log de auditoría."""
    # Ignorar si es la misma tabla de audit_logs para evitar recursión
    if target.__tablename__ == "audit_logs":
        return
    
    table = target.__tablename__
    record_id = str(getattr(target, "id", None))
    
    if not record_id or record_id == "None":
        return
    
    old_values = None
    new_values = None
    
    if action == "UPDATE":
        state = inspect(target)
        old_values = {}
        new_values = {}
        
        # Obtener valores antiguos y nuevos solo de campos modificados
        for attr in state.mapper.column_attrs:
            history = state.attrs[attr.key].history
            if history.has_changes():
                if history.deleted:
                    old_val = history.deleted[0]
                    # Serializar tipos especiales
                    if hasattr(old_val, 'isoformat'):
                        old_val = old_val.isoformat()
                    elif hasattr(old_val, '__dict__'):
                        old_val = str(old_val)
                    old_values[attr.key] = old_val
                
                if history.added:
                    new_val = history.added[0]
                    # Serializar tipos especiales
                    if hasattr(new_val, 'isoformat'):
                        new_val = new_val.isoformat()
                    elif hasattr(new_val, '__dict__'):
                        new_val = str(new_val)
                    new_values[attr.key] = new_val
        
        # Si no hay cambios reales, no crear log
        if not old_values and not new_values:
            return
            
    elif action == "DELETE":
        old_values = get_state(target)
    elif action == "CREATE":
        new_values = get_state(target)
    
    # Obtener user_id desde session.info (se configurará en get_db)
    # session.info puede estar en session directamente o en sync_session para AsyncSession
    user_id = None
    try:
        if hasattr(session, 'info') and session.info is not None:
            user_id = session.info.get("user_id", None)
    except (AttributeError, KeyError):
        pass
    
    audit = AuditLog(
        user_id=user_id,
        action=action,
        table_name=table,
        record_id=record_id,
        old_values=old_values,
        new_values=new_values,
    )
    
    session.add(audit)


@event.listens_for(Session, "after_flush")
def receive_after_flush(session, flush_context):
    """Listener que captura cambios en la sesión (funciona para Session y AsyncSession)."""
    # CREATE - nuevos objetos
    for obj in session.new:
        try:
            save_audit(session, "CREATE", obj)
        except Exception:
            # Si hay error, continuar con los demás
            # No queremos que un error en auditoría rompa la transacción
            pass
    
    # UPDATE - objetos modificados
    for obj in session.dirty:
        if session.is_modified(obj):
            try:
                save_audit(session, "UPDATE", obj)
            except Exception:
                pass
    
    # DELETE - objetos eliminados
    for obj in session.deleted:
        try:
            save_audit(session, "DELETE", obj)
        except Exception:
            pass

