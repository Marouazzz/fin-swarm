from tools.audit import log_audit_event, record_failure
from utils.state import InvestigationState
from tools.supervisor import get_transaction, create_investigation


# Initialize a new investigation only once per workflow.
def initialize_investigation(state: InvestigationState) -> dict:
    """Create an investigation and initialize the shared state."""

    # Retrieve the target transaction from PostgreSQL.
    transaction = get_transaction(state["target_tx_id"])

    # Create a new investigation for the sender account.
    investigation = create_investigation(
        transaction["tx_id"],
        transaction["source_id"]
    )

    # Initialize the investigation context.
    try:
        log_audit_event(
            investigation["investigation_id"], "supervisor", "investigation_created",
            {"tx_id": state["target_tx_id"], "cycle_count": investigation["cycle_count"]},
        )
    except Exception as exc:
        record_failure(investigation["investigation_id"], "initialize", exc)
        raise
    return {
        "investigation_id": investigation["investigation_id"],
        "target_account_id": investigation["target_account_id"],
        "cycle_count": investigation["cycle_count"],
        "gnn_result": None,
    }