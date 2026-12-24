from utils.state import InvestigationState
from tools.historical import get_historical_cases
from tools.findings import save_agent_finding


def historical_investigator(state: InvestigationState) -> dict:
    tx_id = state["target_tx_id"]
    investigation_id = state["investigation_id"]

    result = get_historical_cases(tx_id)
    total = result["total_similar_cases"]
    fraud_cnt = result["confirmed_fraud_count"]
    legit_cnt = result["legitimate_count"]
    fp_cnt = result["false_positive_count"]

    summary = (
        f"Found {total} similar historical case(s): "
        f"{fraud_cnt} confirmed fraud, {legit_cnt} legitimate, {fp_cnt} false positive."
    )
    confidence = round(fraud_cnt / total, 2) if total > 0 else 0.5
    evidence = [{
        "tx_id": tx_id,
        "total_similar_cases": total,
        "confirmed_fraud_count": fraud_cnt,
        "legitimate_count": legit_cnt,
        "false_positive_count": fp_cnt,
        "matched_tx_ids": [c["tx_id"] for c in result["cases"]],
    }]

    save_agent_finding(
        investigation_id=investigation_id,
        tx_id=tx_id,
        agent_name="historical_investigator",
        agent_group="B",
        summary=summary,
        evidence_refs=evidence,
        confidence=confidence,
    )

    return {
        "historical_result": result,
        "findings": [{"agent": "historical_investigator", "summary": summary, "confidence": confidence}],
        "evidence_refs": [c["tx_id"] for c in result["cases"]],
    }
