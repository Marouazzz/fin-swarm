"""Routes REST appelées par le frontend (voir frontend/src/api/client.ts).

Chaque route renvoie pour l'instant 501 "Not Implemented", sauf /api/health.
Les signatures, les paramètres et les modèles de réponse sont le contrat à respecter.
"""
from typing import Literal

from fastapi import APIRouter, Query

from .. import db
from ..schemas import (
    Alert,
    AlertDetail,
    Client,
    DecisionRequest,
    Health,
    Stats,
    Transaction,
    TransactionCreate,
)

router = APIRouter(prefix="/api")


@router.get("/health", response_model=Health, response_model_by_alias=True)
def health() -> Health:
    """État de la base. Affiché en haut à droite du frontend."""
    return Health(database="connected" if db.ping() else "disconnected", mode="api")


@router.get("/clients", response_model=list[Client], response_model_by_alias=True)
def list_clients() -> list[Client]:
    """Liste des clients avec leur carte (4 derniers chiffres) et leur solde.

    TODO : SELECT clients JOIN cards.
    """
    raise NotImplementedError("GET /api/clients")


@router.get("/transactions", response_model=list[Transaction], response_model_by_alias=True)
def list_transactions(limit: int = Query(50, ge=1, le=500)) -> list[Transaction]:
    """Dernières transactions, de la plus récente à la plus ancienne.

    TODO : SELECT … FROM transactions JOIN clients (noms émetteur/bénéficiaire) ORDER BY created_at DESC LIMIT %s.
    """
    raise NotImplementedError("GET /api/transactions")


@router.post("/transactions", response_model=Transaction, response_model_by_alias=True, status_code=201)
def create_transaction(body: TransactionCreate) -> Transaction:
    """Crée une transaction (appelé par le simulateur).

    TODO :
      - vérifier que sender_id != receiver_id et que les deux clients existent (sinon 400) ;
      - générer l'id : 'TX-' || nextval('transaction_number') ;
      - INSERT avec status='received' et les signaux ;
      - enregistrer les signaux dans security_events si besoin ;
      - le trigger PostgreSQL envoie NOTIFY new_transaction → pipeline.process_transaction ;
      - diffuser "transaction.created" (realtime.manager.broadcast) ;
      - renvoyer la transaction créée.
    """
    raise NotImplementedError("POST /api/transactions")


@router.get("/alerts", response_model=list[Alert], response_model_by_alias=True)
def list_alerts(status: Literal["open", "closed", "all"] = "open") -> list[Alert]:
    """Alertes filtrées par statut, les plus récentes d'abord.

    TODO : SELECT alerts JOIN transactions JOIN clients LEFT JOIN decisions.
    """
    raise NotImplementedError("GET /api/alerts")


@router.get("/alerts/{alert_id}", response_model=AlertDetail, response_model_by_alias=True)
def get_alert(alert_id: str) -> AlertDetail:
    """Détail d'une alerte : transaction, résultats des 3 agents, rapport, déroulé.

    TODO : alerts + transactions + agent_results + reports + decisions + audit_events. 404 si absente.
    """
    raise NotImplementedError("GET /api/alerts/{id}")


@router.post("/alerts/{alert_id}/decision", response_model=AlertDetail, response_model_by_alias=True)
def decide(alert_id: str, body: DecisionRequest) -> AlertDetail:
    """Décision de l'admin.

    TODO :
      - 404 si l'alerte n'existe pas, 409 si elle est déjà fermée ;
      - INSERT INTO decisions ; alerts.status = 'closed' ;
      - transaction : 'approve' → 'approved' (+ soldes), 'block' → 'blocked',
        'request_verification' → reste 'pending_review' ;
      - audit_events ; diffuser "transaction.updated" et "alert.updated" ;
      - renvoyer l'AlertDetail à jour.
    """
    raise NotImplementedError("POST /api/alerts/{id}/decision")


@router.get("/stats", response_model=Stats, response_model_by_alias=True)
def stats() -> Stats:
    """Chiffres de la page Alertes.

    TODO : transactions du jour, alertes ouvertes, transactions bloquées,
    délai moyen entre alerts.created_at et decisions.decided_at (en minutes).
    """
    raise NotImplementedError("GET /api/stats")
