from typing import Any
from psycopg import Error
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError


def save_agent_finding(
    investigation_id: str,
    tx_id: int,
    agent_name: str,
    agent_group: str,
    summary: str,
    evidence_refs: list[Any],
    confidence: float | None = None,
) -> int:
    """Persist a specialist finding to PostgreSQL agent_findings for an active investigation."""
    query = """
        INSERT INTO agent_findings (
            investigation_id,
            agent_name,
            agent_group,
            summary,
            confidence,
            evidence_refs
        )
        SELECT
            investigation_id,
            %s,
            %s,
            %s,
            %s,
            %s
        FROM investigations
        WHERE investigation_id = %s
          AND target_tx_id = %s
          AND status = 'running'
        RETURNING finding_id
    """
    try:
        pool = get_connection_pool()
        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    query,
                    (
                        agent_name,
                        agent_group,
                        summary,
                        confidence,
                        Jsonb(evidence_refs),
                        investigation_id,
                        tx_id,
                    ),
                )
                row = cur.fetchone()
                if row is None:
                    raise DatabaseError("No matching active investigation found")
                return row["finding_id"]
    except Error as e:
        raise DatabaseError(f"Failed to save {agent_name} finding") from e


def update_investigation_gnn_score(investigation_id: str, gnn_score: float) -> None:
    """Persist the GNN fraud probability on the active investigation row."""
    query = """
        UPDATE investigations
        SET gnn_score = %s
        WHERE investigation_id = %s
    """
    try:
        pool = get_connection_pool()
        with pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (gnn_score, investigation_id))
    except Error as e:
        raise DatabaseError("Failed to update investigation gnn_score") from e
