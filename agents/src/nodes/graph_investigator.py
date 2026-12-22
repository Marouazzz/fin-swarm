from utils.state import InvestigationState
from tools.graph_investigator import get_neighbor_transactions,call_gnn_service




def graph_investigator(state:InvestigationState):
    transactions  = get_neighbor_transactions.invoke({"tx_id" : state["target_tx_id"]})
    gnn_prediction = call_gnn_service.invoke({"target" : transactions["target"], "neighbors" : transactions["neighbors"]})

    return {"gnn_result" : gnn_prediction}
