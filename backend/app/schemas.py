"""
Contrat d'API entre le backend et le frontend.

Les champs sont en snake_case côté Python et sont envoyés en camelCase (alias automatiques).
Si vous modifiez un modèle ici, modifiez aussi frontend/src/api/.
"""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

RiskLevel = Literal["low", "medium", "high", "critical"]
# to_review = suspect, en attente d'un analyste ; waiting_client = vérification demandée au client.
PaymentStatus = Literal["approved", "to_review", "waiting_client", "blocked"]
Decision = Literal["approve", "block", "request_verification"]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Health(CamelModel):
    database: Literal["connected", "disconnected"]


# ---------------------------------------------------------------- paiements


class TransactionInfo(CamelModel):
    tx_id: int
    source_id: str
    target_id: str
    amount: float
    location: str
    tx_type: str


class PaymentCreate(CamelModel):
    source_id: str = Field(min_length=1, max_length=64)
    target_id: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=1_000_000_000, allow_inf_nan=False)
    location: str = Field(min_length=1, max_length=64)
    tx_type: str = Field(min_length=1, max_length=64)


class Payment(TransactionInfo):
    # Vides pour les anciennes transactions du jeu de données S-FFSD.
    status: Optional[PaymentStatus] = None
    is_alert: bool = False
    score: Optional[int] = None
    reasons: list[str] = []
    created_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None
    investigation_id: Optional[str] = None
    investigation_status: Optional[str] = None
    risk_level: Optional[RiskLevel] = None


class SenderProfile(CamelModel):
    account_id: str
    tx_count: int
    average_amount: float
    usual_target: str
    usual_location: str
    usual_type: str
    # Valeurs jamais utilisées par ce client, pour simuler un compte piraté.
    new_target: str
    new_location: str
    new_type: str


class DecisionEntry(CamelModel):
    at: datetime
    decision: Decision
    comment: str = ""


class AlertDetail(Payment):
    history: list[DecisionEntry]
    sender_tx_count: int
    sender_average_amount: Optional[float] = None


class DecisionRequest(CamelModel):
    decision: Decision
    comment: str = Field(default="", max_length=1000)


class SimulatorOptions(CamelModel):
    senders: list[str]
    targets: list[str]
    locations: list[str]
    types: list[str]
    restricted_target: str


class Stats(CamelModel):
    payments_today: int
    auto_approved_today: int
    to_review: int
    waiting_client: int
    blocked_amount: float
    false_alerts: int  # alertes validées par l'analyste
    confirmed_frauds: int  # alertes bloquées par l'analyste


# ---------------------------------------------------------------- enquêtes (agents LangGraph)

class InvestigateRequest(CamelModel):
    tx_id: int = Field(gt=0, le=2**63 - 1)


class InvestigationStarted(CamelModel):
    investigation_id: str


class Investigation(CamelModel):
    investigation_id: str
    # "pending" = enquête terminée, mais le critique n'a pas validé toutes les preuves.
    status: Literal["pending", "running", "completed", "failed"]
    risk_level: Optional[RiskLevel] = None
    gnn_score: Optional[float] = None
    cycle_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    transaction: TransactionInfo
    selected_agents: list[str]  # choisis par le superviseur
    finished_agents: list[str]  # ceux qui ont déjà enregistré un résultat
    error: Optional[str] = None


class RiskFactor(CamelModel):
    source: str
    points: int
    reason: str


class AgentFinding(CamelModel):
    agent: str
    summary: str
    confidence: Optional[float] = None


class AffectedAccount(CamelModel):
    account_id: str
    role: str
    amount_sent: float
    amount_received: float
    tx_count: int


class ExposureBreakdown(CamelModel):
    target_transaction: float
    sender_other_transactions: float
    confirmed_fraud_to_same_receiver: float


class FinancialImpact(CamelModel):
    total_exposed_amount: float
    breakdown: ExposureBreakdown
    affected_account_count: int
    affected_accounts: list[AffectedAccount]  # 20 comptes au maximum
    related_flow_count: int


class InvestigationReport(CamelModel):
    investigation_id: str
    created_at: datetime
    risk_level: RiskLevel
    risk_score: int
    risk_factors: list[RiskFactor]
    summary: str
    verified: bool
    findings: list[AgentFinding]
    financial_impact: FinancialImpact
    next_steps: list[str]
    open_questions: list[str]


class AuditEvent(CamelModel):
    event_id: int
    created_at: datetime
    actor: str
    action: str
    details: dict[str, Any]
