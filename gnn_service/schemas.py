from typing import List, Optional
from pydantic import BaseModel


class TransactionItem(BaseModel):
    """Raw transaction record matching PostgreSQL / S-FFSD columns."""
    time_step: int
    source_id: str
    target_id: str
    amount: float
    location: str
    tx_type: str
    label: int = 2


class RawPredictRequest(BaseModel):
    """Raw transaction subgraph input; gnn_service runs feature engineering server-side."""
    target: TransactionItem
    neighbors: List[TransactionItem] = []


class PredictRequest(BaseModel):
    """Pre-engineered input payload for RGTAN graph inference."""
    num_nodes: int
    edges_src: List[int]
    edges_dst: List[int]
    node_features: List[List[float]]       # shape: [num_nodes, 126]
    cat_features: List[List[int]]          # shape: [num_nodes, 3] (Target, Location, Type)
    neigh_features: List[List[float]]      # shape: [num_nodes, 6] (risk-aware neighbor stats)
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
