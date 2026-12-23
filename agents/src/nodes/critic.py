import json

from utils.llm import get_llm
from utils.schemas import CriticDecision
from prompts.critic import CRITIC_PROMPT

from utils.state import InvestigationState
from tools.critic import (
    get_agent_findings,
    check_missing_evidence,
    check_contradictions,
)


# Ask the LLM to review investigation evidence
# and return a structured verification decision.
def get_critic_decision(context: dict) -> CriticDecision:
    """Evaluate investigation findings using the Critic LLM."""

    # Initialize the shared language model.
    llm = get_llm()

    # Enforce the expected response structure.
    structured_llm = llm.with_structured_output(
        CriticDecision,
        method="json_schema",
        strict=True
    )

    # Combine fixed instructions with dynamic evidence.
    messages = [
        ("system", CRITIC_PROMPT),
        ("human", json.dumps(context))
    ]

    # Return the validated Pydantic response.
    return structured_llm.invoke(messages)

# Enforce deterministic validation rules on the Critic's decision.
# Prevent the LLM from ignoring missing evidence or contradictions.
def validate_critic_decision(
    decision: CriticDecision,
    missing_agents: list[str],
    contradictions: list[dict],
    selected_agents: list[str],
    available_agents: list[str],
) -> CriticDecision:
    """Validate the Critic decision before workflow routing."""

    # Collect agents requiring additional investigation.
    agents_to_retry = set(decision.agents_to_retry)

    # Include specialists with missing evidence.
    agents_to_retry.update(missing_agents)

    # Include specialists responsible for contradictions.
    for issue in contradictions:
        agents_to_retry.add(issue["agent"])

    # Only allow selected and available specialists.
    allowed_agents = set(selected_agents) & set(available_agents)

    if not agents_to_retry.issubset(allowed_agents):
        raise ValueError("Invalid or unavailable retry agent")

    # Combine deterministic and LLM-detected issues.
    # Normalize bare agent names before merging LLM and Python findings.
    missing_evidence = []
    for item in decision.missing_evidence:
        item = item.strip()
        if item and item not in missing_agents:
            missing_evidence.append(item)

    for agent in missing_agents:
        missing_evidence.append(f"Missing evidence from {agent}")

    missing_evidence = list(dict.fromkeys(missing_evidence))

    detected_contradictions = list(decision.contradictions)

    for issue in contradictions:
        detected_contradictions.append(
            f"{issue['agent']}: {issue['reason']}"
        )

    # Force reinvestigation when unresolved issues exist.
    if (
        missing_evidence
        or detected_contradictions
        or agents_to_retry
        or decision.decision == "reinvestigate"
    ):
        if not agents_to_retry:
            raise ValueError("Reinvestigation requires a target agent")

        return CriticDecision(
            decision="reinvestigate",
            agents_to_retry=sorted(agents_to_retry),
            missing_evidence=missing_evidence,
            contradictions=detected_contradictions,
            feedback=(
                "Additional investigation required. "
                "Review the reported missing evidence and contradictions."
                if decision.decision == "validated"
                else decision.feedback
            ),
        )

    # Accept the investigation when all checks pass.
    return decision

# Coordinate deterministic checks and LLM-based verification.
# Return the final Critic assessment to the shared state.
def critic(state: InvestigationState) -> dict:
    """Review investigation evidence and request retries if needed."""

    # 1. Retrieve investigation information.
    investigation_id = state["investigation_id"]
    tx_id = state["target_tx_id"]
    selected_agents = state["selected_agents"]
    available_agents = state["available_agents"]

    if not selected_agents:
        raise ValueError("No specialists selected for review")

    # 2. Retrieve the latest findings of selected specialists.
    findings = get_agent_findings(investigation_id)

    latest_findings = {}

    for finding in findings:
        agent = finding["agent_name"]

        if agent in selected_agents:
            latest_findings[agent] = finding

    findings = list(latest_findings.values())

    # 3. Retrieve the GNN prediction when applicable.
    gnn_result = None

    if "graph_investigator" in selected_agents:
        gnn_result = state.get("gnn_result")

    # 4. Detect missing specialist evidence.
    missing_agents = check_missing_evidence(
        selected_agents,
        findings,
        gnn_result
    )

    # 5. Detect logical contradictions.
    contradictions = check_contradictions(
        tx_id,
        findings,
        gnn_result
    )

    # 6. Prepare the LLM verification context.
    context = {
        "tx_id": tx_id,
        "selected_agents": selected_agents,
        "available_agents": available_agents,
        "findings": findings,
        "gnn_result": gnn_result,
        "missing_evidence": missing_agents,
        "contradictions": contradictions,
        "cycle_count": state.get("cycle_count", 0)
    }

    # 7. Request the LLM assessment.
    decision = get_critic_decision(context)

    # 8. Apply deterministic business guardrails.
    validated_decision = validate_critic_decision(
        decision=decision,
        missing_agents=missing_agents,
        contradictions=contradictions,
        selected_agents=selected_agents,
        available_agents=available_agents,
    )

    # 9. Return the verification results to LangGraph.
    return {
        "critic_decision": validated_decision.decision,
        "critic_feedback": validated_decision.feedback,
        "agents_to_retry": validated_decision.agents_to_retry,
        "missing_evidence": validated_decision.missing_evidence,
        "contradictions": validated_decision.contradictions,
    }