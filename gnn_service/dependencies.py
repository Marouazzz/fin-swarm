import os
from typing import Optional
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from fastapi import HTTPException

from config import settings
from rgtan_model import RGTAN

_model: Optional[RGTAN] = None


def load_rgtan_model() -> RGTAN:
    global _model
    if not os.path.exists(settings.MODEL_PATH):
        raise RuntimeError(f"Model weights not found at {settings.MODEL_PATH}")

    state_dict = torch.load(settings.MODEL_PATH, map_location=settings.DEVICE, weights_only=True)

    # Infer categorical embedding sizes from checkpoint
    cat_data = {}
    for col in settings.CAT_FEATURES:
        key = f"n2v_mlp.cat_table.{col}.weight"
        max_id = (state_dict[key].shape[0] - 1) if key in state_dict else 10
        cat_data[col] = [0, max_id]
    ref_df = pd.DataFrame(cat_data)

    # Infer neighbor feature dimension from checkpoint (RGTAN expects a dict)
    nei_key = "n2v_mlp.nei_feat_mlp.0.weight"
    nei_dim = state_dict[nei_key].shape[1] if nei_key in state_dict else 6
    neigh_df = {
        f"f{i}": np.zeros(2, dtype=np.float32)
        for i in range(nei_dim)
    }

    m = RGTAN(
        in_feats=settings.IN_FEATS,
        hidden_dim=settings.HID_DIM // 4,
        n_classes=2,
        heads=[4] * settings.N_LAYERS,
        activation=nn.PReLU(),
        n_layers=settings.N_LAYERS,
        drop=[0.2, 0.1],
        device=settings.DEVICE,
        gated=True,
        ref_df=ref_df,
        cat_features=settings.CAT_FEATURES,
        neigh_features=neigh_df,
        nei_att_head=settings.NEI_ATT_HEAD,
    )
    m.load_state_dict(state_dict, strict=False)
    m.to(settings.DEVICE)
    m.eval()
    _model = m
    return _model


def get_model() -> RGTAN:
    """FastAPI dependency that provides the loaded RGTAN model."""
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return _model


def is_model_loaded() -> bool:
    return _model is not None
