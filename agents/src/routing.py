from config.workflow import MAX_CYCLES
from utils.state import InvestigationState

# Specialist nodes supported by the current workflow.
SUPPORTED_AGENTS = {
    "graph_investigator",
    "behavioral_analyst",
    "historical_investigator",
    "compliance",
}


# Route the investigation to the specialists selected
# by the Supervisor for the current execution cycle.
def route_after_supervisor(state: InvestigationState) -> list[str]:
    """Return the specialist nodes to execute."""

    agents_to_run = state.get("agents_to_run", [])

    if not agents_to_run:
        raise ValueError("No specialists selected for execution")

    if not set(agents_to_run).issubset(SUPPORTED_AGENTS):
        raise ValueError("Unsupported specialist requested")

    return list(dict.fromkeys(agents_to_run))


# Decide whether to finalize the investigation,
# retry selected agents or stop with unresolved evidence.
def route_after_critic(state: InvestigationState) -> str:
    """Determine the next workflow step after verification."""

    decision = state.get("critic_decision")
    cycle_count = state.get("cycle_count", 0)

    # Complete a successfully verified investigation.
    if decision == "validated":
        return "finalize"

    # Handle unresolved evidence or contradictions.
    if decision == "reinvestigate":

        # Prevent infinite investigation loops.
        if cycle_count >= MAX_CYCLES:
            return "unresolved"

        # Ensure that a retry has a valid target.
        if not state.get("agents_to_retry"):
            return "unresolved"

        return "supervisor"

    # Reject unexpected Critic decisions.
    raise ValueError("Invalid Critic decision")


# Close the investigation once its report is saved.
# Only a validated investigation can be marked as completed.
def route_after_report(state: InvestigationState) -> str:
    """Choose the final status step from the Critic decision."""
    return "finalize" if state.get("critic_decision") == "validated" else "unresolved"
