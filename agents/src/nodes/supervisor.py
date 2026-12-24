import json
import os

from utils.llm import get_llm
from utils.schemas import SupervisorDecision
from prompts.supervisor import SUPERVISOR_PROMPT
from tools.audit import log_audit_event
from tools.graph_investigator import check_gnn_health
from routing import SUPPORTED_AGENTS
from utils.state import InvestigationState
from tools.supervisor import get_transaction, increment_cycle_count
from config.workflow import MAX_CYCLES
from config.compliance_rules import MAX_TRANSACTION_AMOUNT

# Ask the LLM to select relevant specialist agents
# and validate its decision using Pydantic.
def get_supervisor_decision(context: dict) -> SupervisorDecision:

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        SupervisorDecision,
        method="json_schema",
        strict=True
    )

    messages = [
        ("system", SUPERVISOR_PROMPT),
        ("human", json.dumps(context))
    ]

    return structured_llm.invoke(messages)


# Enforce business rules on the LLM decision before routing.
def validate_supervisor_decision(
    decision: SupervisorDecision,
    available_agents: list[str],
) -> SupervisorDecision:
    """Validate the initial selection. Retries follow the Critic's targets."""
    # Keep only available agents and remove duplicates.
    selected_agents = []

    for agent in decision.selected_agents:
        if agent in available_agents and agent not in selected_agents:
            selected_agents.append(agent)

    if "compliance" in available_agents and "compliance" not in selected_agents:
        selected_agents.append("compliance")

    # Prevent execution without valid specialists.
    if not selected_agents:
        raise ValueError("No valid agents selected")

    return SupervisorDecision(
        selected_agents=selected_agents,
        priority=decision.priority,
        reason=decision.reason,
    )


# Select specialists once, then retry only those requested by the Critic.
def supervisor(state: InvestigationState) -> dict:
    """Return the specialists to run during this cycle."""

    available_agents = sorted(SUPPORTED_AGENTS)

    # Preserve selected_agents so the Critic can review the whole investigation.
    if state.get("critic_decision") == "reinvestigate":
        if state.get("cycle_count", 0) >= MAX_CYCLES:
            raise ValueError("Reinvestigation limit reached")

        retry = list(dict.fromkeys(state.get("agents_to_retry", [])))
        allowed = set(available_agents).intersection(
            state.get("selected_agents", []),
            state.get("available_agents", available_agents),
        )
        if not retry or not set(retry).issubset(allowed):
            raise ValueError("Invalid reinvestigation request")

        cycle_count = increment_cycle_count(state["investigation_id"])
        log_audit_event(
            state["investigation_id"], "supervisor", "cycle_incremented",
            {"agents_to_run": retry, "cycle_count": cycle_count},
        )
        return {
            "agents_to_run": retry,
            "cycle_count": cycle_count,
        }

    if not check_gnn_health():
        available_agents.remove("graph_investigator")

    # Load transaction details only for the initial decision.
    transaction = get_transaction(state["target_tx_id"])
    amount = transaction["amount"]
    amount_check = {
        "limit": MAX_TRANSACTION_AMOUNT,
        "exceeded": amount > MAX_TRANSACTION_AMOUNT,
        "multiple": round(amount / MAX_TRANSACTION_AMOUNT, 4),
    }

    # Prepare the dynamic context for the LLM.
    context = {
        "amount": amount,
        "R001": amount_check,
        "location": transaction["location"],
        "transaction_type": transaction["tx_type"],
        "cycle_count": state.get("cycle_count", 0),
        "available_agents": available_agents,
    }

    # Ask the LLM to select appropriate specialists.
    decision = get_supervisor_decision(context)

    # Enforce deterministic business rules.
    validated_decision = validate_supervisor_decision(
        decision=decision,
        available_agents=available_agents,
    )

    # Optional setting in agents/.env: run every available specialist.
    if os.getenv("RUN_ALL_AGENTS", "").strip().lower() == "true":
        validated_decision.selected_agents = list(available_agents)

    # Preserve the model's original explanation separately for review.
    if amount_check["exceeded"]:
        facts = (
            f"Amount {amount} exceeds the R001 limit of {MAX_TRANSACTION_AMOUNT}. "
            "Compliance must verify the excess."
        )
        if validated_decision.priority == "low":
            validated_decision.reason = facts + " The proposed low priority needs review."
        elif not decision.reason.strip():
            validated_decision.reason = facts
        elif "R001" not in decision.reason.upper():
            validated_decision.reason = f"R001 — {decision.reason.strip()}"

    log_audit_event(
        state["investigation_id"], "supervisor", "agents_selected",
        {
            "available_agents": available_agents,
            "unavailable_agents": sorted(SUPPORTED_AGENTS.difference(available_agents)),
            "proposed_agents": decision.selected_agents,
            "selected_agents": validated_decision.selected_agents,
            "priority": validated_decision.priority,
            "reason": validated_decision.reason,
            "proposed_reason": decision.reason,
            "R001": amount_check,
            "cycle_count": context["cycle_count"],
        },
    )

    # Return updates to the shared LangGraph state.
    return {
        "target_account_id": transaction["source_id"],
        "selected_agents": validated_decision.selected_agents,
        "agents_to_run": validated_decision.selected_agents,
        "available_agents": available_agents,
        "priority": validated_decision.priority,
        "reason": validated_decision.reason,
        "cycle_count": context["cycle_count"],
    }
