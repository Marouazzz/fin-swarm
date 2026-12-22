from fastapi import APIRouter

from config import settings
from dependencies import is_model_loaded
from schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        device=settings.DEVICE,
        model_loaded=is_model_loaded(),
        model_path=settings.MODEL_PATH,
    )
