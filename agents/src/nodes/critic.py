import json

from utils.llm import get_llm
from utils.schemas import CriticDecision
from prompts.critic import CRITIC_PROMPT

from tools.audit import log_audit_event
from tools.graph_investigator import check_gnn_health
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

def requested_retries(decision: CriticDecision, missing_agents: list[str],
                      contradictions: list[dict]) -> set[str]:
    """Combine model requests with the specialists implicated by evidence checks."""
    return set(decision.agents_to_retry).union(
        missing_agents, (issue["agent"] for issue in contradictions)
    )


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

    agents_to_retry = requested_retries(decision, missing_agents, contradictions)

    # Only allow selected and available specialists.
    allowed_agents = set(selected_agents) & set(available_agents)

    rejected = sorted(agents_to_retry - allowed_agents)
    agents_to_retry.intersection_update(allowed_agents)

    # Combine deterministic and LLM-detected issues.
    # Normalize bare agent names before merging LLM and Python findings.
    missing_evidence = []
    if rejected:
        missing_evidence.append("Retry unavailable or not selected: " + ", ".join(rejected))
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
        detected_contradictions = list(dict.fromkeys(detected_contradictions))
        reasons = missing_evidence + detected_contradictions
        if reasons:
            feedback = "Review required: " + " | ".join(reasons)
        elif decision.decision == "reinvestigate":
            feedback = decision.feedback
        else:
            feedback = "Review requested for " + ", ".join(sorted(agents_to_retry))

        return CriticDecision(
            decision="reinvestigate",
            agents_to_retry=sorted(agents_to_retry),
            missing_evidence=missing_evidence,
            contradictions=detected_contradictions,
            feedback=feedback,
        )

    # Accept the investigation when all checks pass.
    return decision

def verified_feedback(finding: dict, gnn_result: dict | None) -> str:
    """Summarize only the latest Compliance evidence after all checks pass."""
    metrics = {
        "R001": "transaction amount",
        "R002": "transaction count",
        "R003": "cumulative amount",
    }
    details = []
    for violation in finding["evidence_refs"][0]["violations"]:
        rule = violation["rule_id"]
        if rule == "R004":
            details.append(f"R004 restricted account {violation['account_id']}")
        else:
            details.append(
                f"{rule} {metrics[rule]} {violation['actual_value']} "
                f"> {violation['threshold']}"
            )
    summary = "; ".join(details) or "no configured rule violations"
    feedback = f"Compliance finding #{finding['finding_id']} confirms {summary}."
    if gnn_result is not None:
        feedback += f" GNN fraud probability: {gnn_result['fraud_probability']}."
    return feedback + " No contradictions or missing evidence detected."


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
        latest_findings,
        gnn_result
    )

    # 5. Detect logical contradictions.
    contradictions = check_contradictions(
        tx_id,
        latest_findings,
        gnn_result
    )

    # Never forward malformed predictions to the model or the audit payload.
    if "graph_investigator" in missing_agents or any(
        issue["agent"] == "graph_investigator" for issue in contradictions
    ):
        gnn_result = None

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

    # Recheck only when a graph retry is requested, including deterministic issues.
    requested = requested_retries(decision, missing_agents, contradictions)
    if ("graph_investigator" in requested and "graph_investigator" in selected_agents
            and not check_gnn_health()):
        available_agents = [a for a in available_agents if a != "graph_investigator"]

    # 8. Apply deterministic business guardrails.
    validated_decision = validate_critic_decision(
        decision=decision,
        missing_agents=missing_agents,
        contradictions=contradictions,
        selected_agents=selected_agents,
        available_agents=available_agents,
    )

    feedback = validated_decision.feedback
    if validated_decision.decision == "validated" and "compliance" in latest_findings:
        feedback = verified_feedback(latest_findings["compliance"], gnn_result)

    # 9. Return the verification results to LangGraph.
    action = (
        "investigation_validated"
        if validated_decision.decision == "validated"
        else "reinvestigation_requested"
    )
    log_audit_event(
        state["investigation_id"], "critic", action,
        {
            "cycle_count": state.get("cycle_count", 0),
            "finding_ids": [item["finding_id"] for item in findings],
            "gnn_result": gnn_result,
            "proposed_decision": decision.decision,
            "proposed_feedback": decision.feedback,
            "proposed_retries": decision.agents_to_retry,
            "available_agents": available_agents,
            "rejected_retries": sorted(requested - set(validated_decision.agents_to_retry)),
            **validated_decision.model_dump(mode="json"),
            "feedback": feedback,
        },
    )
    return {
        "gnn_result": gnn_result,
        "available_agents": available_agents,
        "critic_decision": validated_decision.decision,
        "critic_feedback": feedback,
        "agents_to_retry": validated_decision.agents_to_retry,
        "missing_evidence": validated_decision.missing_evidence,
        "contradictions": validated_decision.contradictions,
    }
