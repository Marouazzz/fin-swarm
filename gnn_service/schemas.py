from typing import List, Optional
from pydantic import BaseModel


class PredictRequest(BaseModel):
    """Input payload for RGTAN graph inference on a target transaction."""
    num_nodes: int
    edges_src: List[int]
    edges_dst: List[int]
    node_features: List[List[float]]       # shape: [num_nodes, 126]
    cat_features: List[List[int]]          # shape: [num_nodes, 3] (Target, Location, Type)
    neigh_features: List[List[float]]      # shape: [num_nodes, 18] (risk-aware neighbor stats)
    labels: Optional[List[int]] = None     # optional; defaults to 2 (unlabeled)
    target_node_idx: int = 0               # index of the transaction to score


class PredictResponse(BaseModel):
    target_node_idx: int
    fraud_probability: float
    predicted_label: int
    device: str


class HealthResponse(BaseModel):
    status: str
    device: str
    model_loaded: bool
    model_path: str
