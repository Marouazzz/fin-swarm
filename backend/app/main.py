"""Point d'entrée du backend FinSwarm.

Lancer, depuis le dossier fin-swarm :
    python -m uvicorn app.main:app --app-dir backend --port 8000
Doc interactive de l'API : http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import payments
from .api.investigations import router as investigations_router
from .api.routes import router
from .config import CORS_ORIGINS


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Prépare la base, puis lance une enquête sur chaque nouvelle alerte.
    stop = payments.start_worker()
    yield
    stop.set()


app = FastAPI(title="FinSwarm API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(psycopg.OperationalError)
def database_down(_: Request, __: psycopg.OperationalError) -> JSONResponse:
    return JSONResponse(
        status_code=503, content={"detail": "La base PostgreSQL ne répond pas. Vérifiez qu'elle est démarrée."}
    )


app.include_router(router)
app.include_router(investigations_router)
