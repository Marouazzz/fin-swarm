from utils.state import InvestigationState
from tools.compliance import (
    evaluate_compliance,
    save_compliance_finding,
)


# Execute compliance checks and publish the findings
# to the shared PostgreSQL Blackboard.
def compliance(state: InvestigationState) -> dict:
    """Evaluate transaction compliance and update the shared state."""

    # 1. Retrieve identifiers from the shared state.
    tx_id = state["target_tx_id"]
    investigation_id = state["investigation_id"]

    # 2. Evaluate the configured compliance rules.
    result = evaluate_compliance(tx_id)

    # 3. Save findings and supporting evidence.
    finding_id = save_compliance_finding(
        investigation_id,
        result
    )

    # 4. Return updates to the LangGraph state.
    return {
        "compliance_result": result,
        "compliance_finding_id": finding_id,
    }