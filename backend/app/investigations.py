"""Lien entre le backend et les agents LangGraph du dossier agents/.

Une enquête dure de quelques secondes à plusieurs minutes. Elle tourne donc en arrière-plan :
start() renvoie son identifiant tout de suite, et le site lit la suite dans PostgreSQL.
"""
import logging
import sys
import threading
from concurrent.futures import Future
from typing import Any, Optional
from uuid import UUID

from . import db
from .config import AGENTS_DIR

logger = logging.getLogger("uvicorn.error")

MAX_RUNNING = 2  # enquêtes en même temps, pour ne pas surcharger Ollama
START_TIMEOUT = 60  # secondes. Le premier lancement est plus long : il charge LangGraph.
STALE_MINUTES = 15  # sans activité pendant ce temps, une enquête abandonnée est affichée en échec

_slots = threading.BoundedSemaphore(MAX_RUNNING)
_active: set[str] = set()  # enquêtes lancées par ce backend et pas encore terminées


class AgentsUnavailable(Exception):
    """Les agents ne peuvent pas être chargés, ou la base ne répond pas."""


class TooManyInvestigations(Exception):
    """MAX_RUNNING enquêtes sont déjà en cours."""


class TransactionNotFound(Exception):
    """La transaction demandée n'existe pas."""


# ---------------------------------------------------------------- lancer une enquête


def add_agents_to_path() -> None:
    """Permet d'importer les modules de agents/src."""
    source = str(AGENTS_DIR / "src")
    if source not in sys.path:
        sys.path.insert(0, source)


def is_busy() -> bool:
    """Une enquête lancée par ce backend est en cours."""
    return bool(_active)


def _load_graph():
    """Importe le graphe des agents : from agent import graph (voir agents/README.md)."""
    add_agents_to_path()
    try:
        from agent import graph
    except ImportError as exc:
        raise AgentsUnavailable(
            f"Impossible de charger les agents ({exc}). "
            "Installez leurs paquets : python -m pip install -r agents/requirements.txt"
        ) from exc
    return graph


def _run(tx_id: int, started: Future) -> None:
    """Exécute toute l'enquête dans un thread. `started` reçoit l'identifiant, ou l'erreur."""
    investigation_id = None
    try:
        # La première étape du graphe (initialize) crée l'enquête et donne son identifiant.
        for update in _load_graph().stream({"target_tx_id": tx_id}, stream_mode="updates"):
            if investigation_id is None:
                investigation_id = update["initialize"]["investigation_id"]
                _active.add(investigation_id)
                started.set_result(investigation_id)
    except Exception as exc:
        if investigation_id is None:
            started.set_exception(exc)
        else:
            # Les agents ont déjà enregistré l'échec dans investigations et audit_events.
            logger.exception("Enquête %s interrompue", investigation_id)
    finally:
        _active.discard(investigation_id)
        _slots.release()


def start(tx_id: int) -> str:
    """Lance une enquête et renvoie son identifiant sans attendre la fin."""
    if not _slots.acquire(blocking=False):
        raise TooManyInvestigations
    started: Future = Future()
    threading.Thread(target=_run, args=(tx_id, started), daemon=True).start()
    try:
        return started.result(timeout=START_TIMEOUT)
    except TimeoutError as exc:
        raise AgentsUnavailable("Les agents ne répondent pas. Vérifiez que PostgreSQL est démarré.") from exc
    except AgentsUnavailable:
        raise
    except Exception as exc:
        # Les exceptions des agents ne sont importables qu'une fois agents/src chargé.
        if type(exc).__name__ == "TransactionNotFoundError":
            raise TransactionNotFound from exc
        logger.exception("Enquête sur la transaction %s non démarrée", tx_id)
        raise AgentsUnavailable(
            f"L'enquête n'a pas pu démarrer ({type(exc).__name__}). "
            "Vérifiez que PostgreSQL est démarré et que agents/.env est correct."
        ) from exc


# ---------------------------------------------------------------- lire une enquête


def get(investigation_id: UUID) -> Optional[dict[str, Any]]:
    """État de l'enquête, transaction étudiée et avancement des agents."""
    with db.get_conn() as conn:
        row = conn.execute(
            """
            SELECT i.investigation_id::text AS investigation_id, i.status, i.risk_level,
                   i.gnn_score, i.cycle_count, i.created_at, i.completed_at,
                   t.tx_id, t.source_id, t.target_id, t.amount, t.location, t.tx_type,
                   GREATEST(
                       i.created_at,
                       (SELECT max(created_at) FROM audit_events WHERE investigation_id = i.investigation_id),
                       (SELECT max(created_at) FROM agent_findings WHERE investigation_id = i.investigation_id)
                   ) < now() - make_interval(mins => %s) AS stale
            FROM investigations i JOIN transactions t ON t.tx_id = i.target_tx_id
            WHERE i.investigation_id = %s
            """,
            (STALE_MINUTES, investigation_id),
        ).fetchone()
        if row is None:
            return None
        events = get_audit(investigation_id, conn)
        finished = conn.execute(
            """
            SELECT agent_name FROM agent_findings WHERE investigation_id = %s
            GROUP BY agent_name ORDER BY min(finding_id)
            """,
            (investigation_id,),
        ).fetchall()

    selected: list[str] = []
    error = None
    for event in events:
        if event["action"] == "agents_selected":
            selected = event["details"].get("selected_agents", [])
        elif event["action"] == "investigation_failed":
            error_type = event["details"].get("error_type", "erreur inconnue")
            error = f"{event['actor']} : {error_type}."
            if error_type in ("ConnectError", "ConnectionError"):
                error += " Vérifiez qu'Ollama est démarré."

    # Le backend a été fermé pendant l'enquête : personne ne mettra jamais son statut à jour.
    if row["status"] == "running" and row["stale"] and row["investigation_id"] not in _active:
        row["status"] = "failed"
        error = "Enquête interrompue : le programme a été arrêté avant la fin."

    return {
        **row,
        "transaction": {k: row[k] for k in ("tx_id", "source_id", "target_id", "amount", "location", "tx_type")},
        "selected_agents": selected,
        "finished_agents": [f["agent_name"] for f in finished],
        "error": error,
    }


def get_report(investigation_id: UUID) -> Optional[dict[str, Any]]:
    """Rapport final, ou None s'il n'existe pas (encore)."""
    with db.get_conn() as conn:
        row = conn.execute(
            """
            SELECT investigation_id::text AS investigation_id, created_at, risk_assessment,
                   financial_impact, open_questions, next_steps, report_body
            FROM final_reports WHERE investigation_id = %s
            """,
            (investigation_id,),
        ).fetchone()
    if row is None:
        return None
    body = row["report_body"]
    return {
        "investigation_id": row["investigation_id"],
        "created_at": row["created_at"],
        "risk_level": row["risk_assessment"],
        "risk_score": body["risk"]["score"],
        "risk_factors": body["risk"]["factors"],
        "summary": body["executive_summary"],
        "verified": body["verification_status"] == "validated",
        "findings": body["findings"],
        "financial_impact": row["financial_impact"],
        "next_steps": row["next_steps"].splitlines(),
        "open_questions": row["open_questions"],
    }


def get_audit(investigation_id: UUID, conn) -> list[dict[str, Any]]:
    """Journal de l'enquête, dans l'ordre."""
    return conn.execute(
        """
        SELECT event_id, created_at, actor, action, details
        FROM audit_events WHERE investigation_id = %s ORDER BY event_id
        """,
        (investigation_id,),
    ).fetchall()
