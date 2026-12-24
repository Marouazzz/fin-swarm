from tools.audit import log_audit_event
from tools.financial_impact import get_financial_impact
from tools.findings import save_agent_finding
from utils.state import InvestigationState


# Runs once, after the Critic has finished. No LLM is involved.
def financial_impact(state: InvestigationState) -> dict:
    """Calculate the exposure and publish it to the shared Blackboard."""
    tx_id = state["target_tx_id"]
    investigation_id = state["investigation_id"]

    impact = get_financial_impact(tx_id)

    summary = (
        f"Total exposed amount: {impact['total_exposed_amount']} across "
        f"{impact['affected_account_count']} account(s) and "
        f"{impact['related_flow_count']} related flow(s) within "
        f"{impact['window']['size']} time steps."
    )

    # Confidence stays empty: this is a calculation, not a prediction.
    finding_id = save_agent_finding(
        investigation_id=investigation_id,
        tx_id=tx_id,
        agent_name="financial_impact",
        agent_group="E",
        summary=summary,
        evidence_refs=[impact],
    )
    log_audit_event(
        investigation_id, "financial_impact", "financial_impact_calculated",
        {
            "finding_id": finding_id,
            "total_exposed_amount": impact["total_exposed_amount"],
            "affected_account_count": impact["affected_account_count"],
            "related_flow_count": impact["related_flow_count"],
        },
    )
    return {"financial_impact_result": impact}
