from utils.state import InvestigationState
from tools.graph_investigator import get_neighbor_transactions, call_gnn_service
from tools.findings import save_agent_finding, update_investigation_gnn_score


def graph_investigator(state: InvestigationState) -> dict:
    tx_id = state["target_tx_id"]
    investigation_id = state["investigation_id"]

    transactions = get_neighbor_transactions(tx_id=tx_id)

    
    gnn_prediction = call_gnn_service(
        target=transactions["target"],
        neighbors=transactions["neighbors"],
    )

    prob = float(gnn_prediction["fraud_probability"])
    label = int(gnn_prediction["predicted_label"])
    neighbors = transactions["neighbors"]
    fraud_neighbors = sum(1 for n in neighbors if n.get("label") == 1)

    summary = (
        f"GNN fraud probability: {prob:.4f} (predicted_label={label}). "
        f"Analyzed {len(neighbors)} neighbor(s), {fraud_neighbors} confirmed fraud."
    )
    evidence = [{
        "tx_id": tx_id,
        "fraud_probability": prob,
        "predicted_label": label,
        "neighbor_count": len(neighbors),
        "fraud_neighbor_count": fraud_neighbors,
        "neighbor_tx_ids": [n["tx_id"] for n in neighbors[:10]],
    }]

    update_investigation_gnn_score(investigation_id, prob)
    save_agent_finding(
        investigation_id=investigation_id,
        tx_id=tx_id,
        agent_name="graph_investigator",
        agent_group="B",
        summary=summary,
        evidence_refs=evidence,
        confidence=prob,
    )

    return {
        "gnn_result": gnn_prediction,
        "findings": [{"agent": "graph_investigator", "summary": summary, "confidence": prob}],
        "evidence_refs": [n["tx_id"] for n in neighbors[:10]],
    }
