"""
Contrat d'API entre le backend et le frontend.

Ces modèles correspondent EXACTEMENT à frontend/src/api/types.ts.
Les champs sont en snake_case côté Python et sont envoyés en camelCase (alias automatiques),
ce que le frontend attend. Si vous modifiez un modèle ici, modifiez aussi types.ts.
"""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

TransactionStatus = Literal["received", "approved", "pending_review", "blocked"]
AlertStatus = Literal["open", "closed"]
Decision = Literal["approve", "block", "request_verification"]
AgentName = Literal["fraud_detection", "behavioral", "reporter"]
Severity = Literal["info", "warning", "critical"]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Client(CamelModel):
    id: str
    name: str
    account_number: str
    balance: float
    card_last4: str
    card_expiry: str  # "MM/AA"
    phone: str  # masqué


class SecuritySignals(CamelModel):
    phone_changed: bool = False
    new_device: bool = False
    password_changed: bool = False


class TransactionCreate(CamelModel):
    sender_id: str
    receiver_id: str
    amount: float = Field(gt=0)
    type: str
    location: str
    signals: SecuritySignals = SecuritySignals()


class Transaction(CamelModel):
    id: str
    created_at: datetime
    sender_id: str
    sender_name: str
    receiver_id: str
    receiver_name: str
    amount: float
    type: str
    location: str
    card_last4: str
    status: TransactionStatus
    fraud_score: Optional[float] = None
    signals: SecuritySignals


class Finding(CamelModel):
    label: str
    value: str
    severity: Severity = "info"


class AgentResult(CamelModel):
    agent: AgentName
    status: Literal["running", "done", "failed"]
    started_at: datetime
    finished_at: Optional[datetime] = None
    score: Optional[float] = None
    summary: str = ""
    findings: list[Finding] = []


class Report(CamelModel):
    facts: list[str]
    hypotheses: list[str]
    recommendation: str
    recommended_action: Decision


class TimelineEvent(CamelModel):
    at: datetime
    label: str


class Alert(CamelModel):
    id: str
    transaction_id: str
    created_at: datetime
    status: AlertStatus
    decision: Optional[Decision] = None
    decided_at: Optional[datetime] = None
    fraud_score: float
    main_reason: str
    sender_name: str
    receiver_name: str
    amount: float


class AlertDetail(Alert):
    transaction: Transaction
    agent_results: list[AgentResult]
    report: Optional[Report] = None
    timeline: list[TimelineEvent]


class DecisionRequest(CamelModel):
    decision: Decision
    comment: Optional[str] = None


class Stats(CamelModel):
    transactions_today: int
    open_alerts: int
    blocked: int
    avg_decision_minutes: Optional[float] = None


class Health(CamelModel):
    database: Literal["connected", "disconnected"]
    mode: Literal["mock", "api"] = "api"


class LiveEvent(CamelModel):
    """Message envoyé sur le WebSocket /ws/events."""

    type: Literal["transaction.created", "transaction.updated", "alert.created", "alert.updated"]
    payload: dict


# ---------------------------------------------------------------- enquêtes (agents LangGraph)

RiskLevel = Literal["low", "medium", "high", "critical"]


class InvestigateRequest(CamelModel):
    tx_id: int = Field(gt=0, le=2**63 - 1)


class InvestigationStarted(CamelModel):
    investigation_id: str


class InvestigatedTransaction(CamelModel):
    tx_id: int
    source_id: str
    target_id: str
    amount: float
    location: str
    tx_type: str


class Investigation(CamelModel):
    investigation_id: str
    # "pending" = enquête terminée, mais le critique n'a pas validé toutes les preuves.
    status: Literal["pending", "running", "completed", "failed"]
    risk_level: Optional[RiskLevel] = None
    gnn_score: Optional[float] = None
    cycle_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    transaction: InvestigatedTransaction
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
