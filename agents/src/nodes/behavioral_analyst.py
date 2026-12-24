from utils.state import InvestigationState
from tools.behavioral import get_account_behavior
from tools.findings import save_agent_finding


def behavioral_analyst(state: InvestigationState) -> dict:
    tx_id = state["target_tx_id"]
    investigation_id = state["investigation_id"]

    behavior = get_account_behavior(tx_id)
    flag_names = (
        "is_amount_spike",
        "is_velocity_burst",
        "is_new_target",
        "is_new_location",
        "is_new_type",
    )
    flags = [k for k in flag_names if behavior.get(k)]

    summary = (
        f"Sender {behavior['source_id']} sent {behavior['current_amount']} "
        f"(avg: {behavior['average_amount']}, z-score: {behavior['amount_z_score']}, "
        f"history: {behavior['history_tx_count']} txs). "
        f"Flags: {', '.join(flags) if flags else 'none'}."
    )
    confidence = min(0.95, 0.2 + 0.15 * len(flags))
    evidence = [{
        "tx_id": tx_id,
        "source_id": behavior["source_id"],
        "current_amount": behavior["current_amount"],
        "average_amount": behavior["average_amount"],
        "amount_z_score": behavior["amount_z_score"],
        "recent_tx_count": behavior["recent_tx_count"],
        "flags": flags,
    }]

    save_agent_finding(
        investigation_id=investigation_id,
        tx_id=tx_id,
        agent_name="behavioral_analyst",
        agent_group="B",
        summary=summary,
        evidence_refs=evidence,
        confidence=round(confidence, 2),
    )

    return {
        "behavioral_result": behavior,
        "findings": [{"agent": "behavioral_analyst", "summary": summary, "confidence": round(confidence, 2)}],
        "evidence_refs": [tx_id],
    }
