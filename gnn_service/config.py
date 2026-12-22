import os
import torch


class Settings:
    APP_TITLE: str = "FinSwarm GNN Inference Service"
    APP_VERSION: str = "1.0.0"
    MODEL_PATH: str = os.getenv("MODEL_PATH", "models/rgtan_S-FFSD.pth")
    DEVICE: str = os.getenv("DEVICE", "cuda:0" if torch.cuda.is_available() else "cpu")

    # RGTAN S-FFSD architecture defaults
    IN_FEATS: int = 126
    HID_DIM: int = 256
    N_LAYERS: int = 2
    NEI_ATT_HEAD: int = 9
    CAT_FEATURES: list[str] = ["Target", "Location", "Type"]


settings = Settings()
