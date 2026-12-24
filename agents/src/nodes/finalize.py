from tools.supervisor import update_investigation_status
from tools.audit import log_audit_event
from utils.state import InvestigationState


# Complete only investigations validated by the Critic.
def finalize(state: InvestigationState) -> dict:
    """Mark a verified investigation as completed."""
    if state.get("critic_decision") != "validated":
        raise ValueError("Cannot finalize an unvalidated investigation")

    result = update_investigation_status(state["investigation_id"], "completed")
    log_audit_event(
        state["investigation_id"], "workflow", "investigation_completed",
        {"status": result["status"], "cycle_count": state.get("cycle_count", 0)},
    )
    return {"status": result["status"]}


# Stop automated retries without claiming successful validation.
def unresolved(state: InvestigationState) -> dict:
    """Keep an inconclusive investigation pending."""
    result = update_investigation_status(state["investigation_id"], "pending")
    log_audit_event(
        state["investigation_id"], "workflow", "investigation_unresolved",
        {"status": result["status"], "cycle_count": state.get("cycle_count", 0)},
    )
    return {"status": result["status"]}
