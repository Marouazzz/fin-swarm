import operator
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import NotRequired, TypedDict


class InvestigationInput(TypedDict):
    target_tx_id: int


class InvestigationState(InvestigationInput):
    investigation_id: NotRequired[str]
    gnn_result: NotRequired[Optional[Dict[str, Any]]]
    behavioral_result: NotRequired[Optional[Dict[str, Any]]]
    historical_result: NotRequired[Optional[Dict[str, Any]]]

    # Shared Blackboard findings & evidence
    findings: NotRequired[Annotated[List[Dict[str, Any]], operator.add]]
    evidence_refs: NotRequired[Annotated[List[int], operator.add]]

    # Supervisor
    target_account_id: NotRequired[str]
    selected_agents: NotRequired[list[str]]
    agents_to_run: NotRequired[list[str]]
    cycle_count: NotRequired[int]
    priority: NotRequired[str]
    reason: NotRequired[str]

    # Compliance
    compliance_result: NotRequired[Dict[str, Any]]
    compliance_finding_id: NotRequired[int]

    # Critic
    critic_decision: NotRequired[str]
    critic_feedback: NotRequired[str]
    agents_to_retry: NotRequired[list[str]]
    missing_evidence: NotRequired[list[str]]
    contradictions: NotRequired[list[str]]

    # Available specialists
    available_agents: NotRequired[list[str]]

    # Financial impact and final report
    financial_impact_result: NotRequired[Dict[str, Any]]
    report_id: NotRequired[int]
    risk_level: NotRequired[str]
    report_summary: NotRequired[str]
    next_steps: NotRequired[list[str]]
    open_questions: NotRequired[list[str]]

    # Workflow finalization
    status: NotRequired[str]
