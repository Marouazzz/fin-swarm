import dgl
import torch
from fastapi import APIRouter, Depends, HTTPException

from config import settings
from dependencies import get_model
from rgtan_model import RGTAN
from schemas import PredictRequest, PredictResponse

router = APIRouter(tags=["Inference"])


@router.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest, model: RGTAN = Depends(get_model)):
    if not (0 <= req.target_node_idx < req.num_nodes):
        raise HTTPException(status_code=400, detail="target_node_idx out of range")

    g = dgl.graph((req.edges_src, req.edges_dst), num_nodes=req.num_nodes).to(settings.DEVICE)
    num_feat = torch.tensor(req.node_features, dtype=torch.float32, device=settings.DEVICE)
    cat_feat = {
        name: torch.tensor([row[i] for row in req.cat_features], dtype=torch.long, device=settings.DEVICE)
        for i, name in enumerate(settings.CAT_FEATURES)
    }
    neigh_dim = len(req.neigh_features[0]) if req.neigh_features else 6
    neigh_feat = {
        f"f{i}": torch.tensor([row[i] for row in req.neigh_features], dtype=torch.float32, device=settings.DEVICE)
        for i in range(neigh_dim)
    }
    lbls = torch.tensor(
        req.labels if req.labels is not None else [2] * req.num_nodes,
        dtype=torch.long,
        device=settings.DEVICE,
    )

    with torch.no_grad():
        blocks = [g] * settings.N_LAYERS
        logits = model(blocks, num_feat, lbls, cat_feat, neigh_feat)
        probs = torch.softmax(logits, dim=1)
        fraud_prob = float(probs[req.target_node_idx, 1].item())
        pred_label = int(torch.argmax(probs[req.target_node_idx]).item())

    return PredictResponse(
        target_node_idx=req.target_node_idx,
        fraud_probability=round(fraud_prob, 6),
        predicted_label=pred_label,
        device=settings.DEVICE,
    )
