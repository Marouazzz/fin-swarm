"""Routes des paiements et des alertes, appelées par frontend/src/api/platform.ts."""
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query

from .. import analytics, db, payments, screening
from ..schemas import (
    AlertDetail,
    Analysis,
    Analytics,
    DecisionRequest,
    Health,
    Payment,
    PaymentCreate,
    Performance,
    SenderProfile,
    SimulatorOptions,
    Stats,
    SystemStatus,
)

router = APIRouter(prefix="/api")


@router.get("/health", response_model=Health, tags=["état"])
def health() -> Health:
    """État de la base. Affiché en haut à droite du site."""
    return Health(database="connected" if db.ping() else "disconnected")


@router.get("/stats", response_model=Stats, tags=["alertes"])
def stats():
    """Chiffres de la page Alertes."""
    return payments.stats()


@router.get("/transactions", response_model=list[Payment], tags=["paiements"])
def list_transactions(
    search: str = Query("", max_length=64),
    status: Literal["all", "approved", "to_review", "waiting_client", "blocked"] = "all",
    risk: Literal["all", "low", "medium", "high"] = "all",
    before: Optional[int] = Query(None, ge=0, le=2**63 - 1),
    limit: int = Query(50, ge=1, le=200),
):
    """Transactions, les plus récentes d'abord. `before` sert à lire la suite."""
    return payments.list_payments(search.strip(), status, risk, before, limit)


@router.get("/transactions/{tx_id}", response_model=Payment, tags=["paiements"])
def get_transaction(tx_id: int):
    """Une transaction, nouvelle ou ancienne."""
    payment = payments.get(tx_id)
    if payment is None:
        raise HTTPException(404, f"La transaction {tx_id} n'existe pas.")
    return payment


@router.get("/transactions/{tx_id}/analysis", response_model=Analysis, tags=["paiements"])
def analyze_transaction(tx_id: int):
    """Contrôle automatique d'une transaction, avec le détail des points. N'écrit rien."""
    get_transaction(tx_id)
    with db.get_conn() as conn:
        return screening.analyze(conn, tx_id)


@router.get("/analytics", response_model=Analytics, tags=["statistiques"])
def get_analytics():
    """Chiffres et séries du tableau de bord."""
    return analytics.overview()


@router.get("/performance", response_model=Performance, tags=["statistiques"])
def get_performance():
    """Qualité du contrôle automatique, mesurée sur des transactions au résultat connu."""
    return analytics.performance()


@router.get("/system", response_model=SystemStatus, tags=["état"])
def system_status():
    """État de la base, du GNN et du modèle de langage."""
    return analytics.system_status()


@router.post("/payments", response_model=Payment, status_code=201, tags=["paiements"])
def create_payment(body: PaymentCreate):
    """Un client fait un paiement : il est enregistré, contrôlé, puis accepté ou mis en attente."""
    try:
        return payments.create(body.model_dump())
    except payments.UnknownAccount as exc:
        raise HTTPException(400, f"Le compte {exc} n'existe pas, ou ne peut pas avoir ce rôle.")


@router.get("/alerts", response_model=list[Payment], tags=["alertes"])
def list_alerts(status: Literal["open", "closed"] = "open"):
    """Alertes ouvertes (les plus risquées d'abord) ou traitées (les plus récentes d'abord)."""
    return payments.list_alerts(closed=status == "closed")


@router.get("/alerts/{tx_id}", response_model=AlertDetail, tags=["alertes"])
def get_alert(tx_id: int):
    """Tout ce que l'analyste doit voir pour décider."""
    alert = payments.get_alert(tx_id)
    if alert is None:
        raise HTTPException(404, f"Aucune alerte pour la transaction {tx_id}.")
    return alert


@router.post("/alerts/{tx_id}/decision", response_model=AlertDetail, tags=["alertes"])
def decide(tx_id: int, body: DecisionRequest):
    """Décision de l'analyste : valider, bloquer, ou demander une vérification au client."""
    get_alert(tx_id)
    try:
        payments.decide(tx_id, body.decision, body.comment.strip(), body.analyst.strip())
    except payments.AlreadyDecided:
        raise HTTPException(409, "Cette alerte a déjà été traitée. Rechargez la page.")
    return get_alert(tx_id)


@router.post("/alerts/{tx_id}/investigate", response_model=AlertDetail, tags=["alertes"])
def investigate_again(tx_id: int):
    """Relance une enquête qui a échoué."""
    get_alert(tx_id)
    if not payments.restart_investigation(tx_id):
        raise HTTPException(409, "Seule une enquête en échec peut être relancée.")
    return get_alert(tx_id)


@router.get("/simulator", response_model=SimulatorOptions, tags=["simulateur"])
def simulator_options():
    """Vrais comptes, lieux et types proposés par le simulateur."""
    return payments.simulator_options()


@router.get("/accounts/{account_id}/profile", response_model=SenderProfile, tags=["simulateur"])
def sender_profile(account_id: str):
    """Habitudes de paiement d'un client."""
    profile = payments.sender_profile(account_id)
    if profile is None:
        raise HTTPException(404, f"Le client {account_id} n'a pas assez de paiements connus.")
    return profile
