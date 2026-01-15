from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.inspection import inspect
from decimal import Decimal
from app.models.audit_log import AuditLog


def serialize_value(value):
    """Serializa un valor a un tipo compatible con JSON."""
    if value is None:
        return None
    # Decimal (de campos Numeric)
    if isinstance(value, Decimal):
        return float(value)
    # datetime, date
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    # Enums u otros objetos
    if hasattr(value, '__dict__'):
        return str(value)
    return value


def get_state(obj):
    """Convierte un objeto SQLAlchemy a dict."""
    state = {}
    for c in obj.__table__.columns:
        try:
            value = getattr(obj, c.key)
            # Serializar tipos especiales
            state[c.key] = serialize_value(value)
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
                    old_values[attr.key] = serialize_value(old_val)
                
                if history.added:
                    new_val = history.added[0]
                    new_values[attr.key] = serialize_value(new_val)
        
        # Si no hay cambios reales, no crear log
        if not old_values and not new_values:
            return
            
    elif action == "DELETE":
        old_values = get_state(target)
    elif action == "CREATE":
        new_values = get_state(target)
    
    # Obtener metadatos desde session.info
    user_id = None
    company_id = None
    point_emission_id = None
    try:
        if hasattr(session, 'info') and session.info is not None:
            user_id = session.info.get("user_id", None)
            company_id = session.info.get("company_id", None)
            point_emission_id = session.info.get("point_emission_id", None)
    except (AttributeError, KeyError):
        pass
    
    audit = AuditLog(
        user_id=user_id,
        company_id=company_id,
        point_emission_id=point_emission_id,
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

