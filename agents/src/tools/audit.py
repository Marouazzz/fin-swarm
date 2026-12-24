from psycopg import Error
from psycopg.types.json import Jsonb

from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError


# Append one event to the investigation history.
def log_audit_event(
    investigation_id: str, actor: str, action: str, details: dict
) -> None:
    """Record a workflow decision and its context in PostgreSQL."""
    query = """
        INSERT INTO audit_events (investigation_id, actor, action, details)
        VALUES (%s, %s, %s, %s)
    """
    try:
        with get_connection_pool().connection() as conn:
            conn.execute(query, (investigation_id, actor, action, Jsonb(details)))
    except Error as exc:
        raise DatabaseError("Failed to record audit event") from exc


def record_failure(investigation_id: str, node: str, error: Exception) -> None:
    """Record the error type without persisting external service messages."""
    from tools.supervisor import update_investigation_status

    try:
        update_investigation_status(investigation_id, "failed")
        log_audit_event(investigation_id, node, "investigation_failed",
                        {"error_type": type(error).__name__})
    except Exception as recording_error:
        error.add_note(f"Failure recording also failed ({type(recording_error).__name__})")
