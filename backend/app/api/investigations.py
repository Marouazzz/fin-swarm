"""Routes des enquêtes : lancer les agents, puis lire l'avancement, le rapport et le journal."""
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException

from .. import db, investigations
from ..schemas import (
    AuditEvent,
    InvestigateRequest,
    Investigation,
    InvestigationReport,
    InvestigationStarted,
)

router = APIRouter(prefix="/api", tags=["enquêtes"])


def _database_down() -> HTTPException:
    return HTTPException(503, "La base PostgreSQL ne répond pas. Vérifiez qu'elle est démarrée.")


@router.post("/investigate", response_model=InvestigationStarted, status_code=202)
def investigate(body: InvestigateRequest) -> InvestigationStarted:
    """Lance une enquête et renvoie son identifiant, sans attendre la fin."""
    try:
        return InvestigationStarted(investigation_id=investigations.start(body.tx_id))
    except investigations.TransactionNotFound:
        raise HTTPException(404, f"La transaction {body.tx_id} n'existe pas.")
    except investigations.TooManyInvestigations:
        raise HTTPException(429, "Trop d'enquêtes sont déjà en cours. Attendez la fin de l'une d'elles.")
    except investigations.AgentsUnavailable as exc:
        raise HTTPException(503, str(exc))


@router.get("/investigations/{investigation_id}", response_model=Investigation)
def get_investigation(investigation_id: UUID) -> Investigation:
    """État de l'enquête et avancement des agents."""
    try:
        row = investigations.get(investigation_id)
    except psycopg.OperationalError:
        raise _database_down()
    if row is None:
        raise HTTPException(404, "Enquête introuvable.")
    return Investigation.model_validate(row)


@router.get("/investigations/{investigation_id}/report", response_model=InvestigationReport)
def get_report(investigation_id: UUID) -> InvestigationReport:
    """Rapport final. 404 tant qu'il n'est pas écrit."""
    try:
        row = investigations.get_report(investigation_id)
    except psycopg.OperationalError:
        raise _database_down()
    if row is None:
        raise HTTPException(404, "Aucun rapport pour cette enquête.")
    return InvestigationReport.model_validate(row)


@router.get("/investigations/{investigation_id}/audit", response_model=list[AuditEvent])
def get_audit(investigation_id: UUID) -> list[AuditEvent]:
    """Journal de l'enquête, du plus ancien au plus récent."""
    try:
        with db.get_conn() as conn:
            rows = investigations.get_audit(investigation_id, conn)
    except psycopg.OperationalError:
        raise _database_down()
    if not rows:
        raise HTTPException(404, "Enquête introuvable.")
    return [AuditEvent.model_validate(r) for r in rows]
