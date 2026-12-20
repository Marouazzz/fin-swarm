"""
Contrat d'API entre le backend et le frontend.

Ces modèles correspondent EXACTEMENT à frontend/src/api/types.ts.
Les champs sont en snake_case côté Python et sont envoyés en camelCase (alias automatiques),
ce que le frontend attend. Si vous modifiez un modèle ici, modifiez aussi types.ts.
"""
from datetime import datetime
from typing import Literal, Optional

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
