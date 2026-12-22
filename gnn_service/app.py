from contextlib import asynccontextmanager
from fastapi import FastAPI

from config import settings
from dependencies import load_rgtan_model
from routes import health, predict


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_rgtan_model()
    yield


app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(predict.router)
