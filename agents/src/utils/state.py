from typing_extensions import TypedDict
from typing import Optional,Dict,Any


class InvestigationState(TypedDict):
    investigation_id: str
    target_tx_id: int
    gnn_result: Optional[Dict[str, Any]]
    behavioral_result : Optional[Dict[str,Any]]
    historical_result : Optional[Dict[str,Any]]