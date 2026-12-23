import dgl
import torch
from fastapi import APIRouter, Depends, HTTPException

from config import settings
from dependencies import get_model
from feature_engineering import build_rgtan_inputs
from rgtan_model import RGTAN
from schemas import PredictRequest, PredictResponse, RawPredictRequest

router = APIRouter(tags=["Inference"])


def _run_inference(req: PredictRequest, model: RGTAN) -> PredictResponse:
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


# @router.post("/predict", response_model=PredictResponse)
# def predict(req: PredictRequest, model: RGTAN = Depends(get_model)):
#     return _run_inference(req, model)


@router.post("/predictions", response_model=PredictResponse)
def predict_raw(req: RawPredictRequest, model: RGTAN = Depends(get_model)):
    engineered = build_rgtan_inputs(
        req.target.model_dump(),
        [n.model_dump() for n in req.neighbors],
    )
    return _run_inference(PredictRequest(**engineered), model)
