import json

from utils.llm import get_llm
from utils.schemas import SupervisorDecision
from prompts.supervisor import SUPERVISOR_PROMPT
from utils.state import InvestigationState
from tools.supervisor import get_transaction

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
    cycle_count: int = 0,
    agents_to_retry: list[str] | None = None,
) -> SupervisorDecision:
    """Validate specialist selection before execution."""

    # Reject invalid cycle counts.
    if cycle_count < 0 or cycle_count > 2:
        raise ValueError("Invalid investigation cycle count")

    # Keep only available agents and remove duplicates.
    selected_agents = []

    for agent in decision.selected_agents:
        if agent in available_agents and agent not in selected_agents:
            selected_agents.append(agent)

    # Enforce compliance during the initial investigation.
    if cycle_count == 0:
        if "compliance" in available_agents:
            if "compliance" not in selected_agents:
                selected_agents.append("compliance")

    # Restrict reinvestigation to agents requested by the Critic.
    else:
        if not agents_to_retry:
            raise ValueError("Missing Critic retry request")

        selected_agents = [
            agent for agent in selected_agents
            if agent in agents_to_retry
        ]

    # Prevent execution without valid specialists.
    if not selected_agents:
        raise ValueError("No valid agents selected")

    return SupervisorDecision(
        selected_agents=selected_agents,
        priority=decision.priority,
        reason=decision.reason,
    )

# Coordinate the initial investigation and select
# relevant specialists using the LLM and business rules.
def supervisor(state: InvestigationState) -> dict:
    """Select specialist agents for an investigation."""

    # 1. Retrieve the transaction from PostgreSQL.
    transaction = get_transaction(state["target_tx_id"])

    # 2. Define currently implemented specialist nodes.
    available_agents = [
       "graph_investigator",
       "compliance",
    ]

    # 3. Prepare the dynamic context for the LLM.
    context = {
        "amount": transaction["amount"],
        "location": transaction["location"],
        "transaction_type": transaction["tx_type"],
        "cycle_count": state.get("cycle_count", 0),
        "available_agents": available_agents,
    }

    # 4. Ask the LLM to select appropriate specialists.
    decision = get_supervisor_decision(context)

    # 5. Enforce deterministic business rules.
    validated_decision = validate_supervisor_decision(
        decision=decision,
        available_agents=available_agents,
        cycle_count=context["cycle_count"],
    )

    # 6. Return updates to the shared LangGraph state.
    return {
        "target_account_id": transaction["source_id"],
        "selected_agents": validated_decision.selected_agents,
        "available_agents": available_agents,
        "priority": validated_decision.priority,
        "reason": validated_decision.reason,
        "cycle_count": context["cycle_count"],
    }
