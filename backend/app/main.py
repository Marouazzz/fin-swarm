"""Point d'entrée du backend FinSwarm.

Lancer :  uvicorn app.main:app --reload --port 8000   (depuis le dossier backend/)
Doc interactive de l'API : http://localhost:8000/docs
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.investigations import router as investigations_router
from .api.routes import router
from .config import CORS_ORIGINS
from .realtime import listen_new_transactions, manager


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Écoute des notifications PostgreSQL en tâche de fond (à implémenter dans realtime.py)
    task = asyncio.create_task(listen_new_transactions())
    yield
    task.cancel()


app = FastAPI(title="FinSwarm API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotImplementedError)
async def not_implemented(_: Request, exc: NotImplementedError) -> JSONResponse:
    """Tant qu'une route n'est pas codée, le frontend reçoit un message clair."""
    return JSONResponse(status_code=501, content={"detail": f"Pas encore implémenté côté backend : {exc}"})


app.include_router(router)
app.include_router(investigations_router)


@app.websocket("/ws/events")
async def events(ws: WebSocket) -> None:
    """Le frontend s'y connecte pour recevoir les événements en direct."""
    await manager.connect(ws)
    try:
        while True:
            await ws.receive_text()  # on ignore ce que le client envoie
    except WebSocketDisconnect:
        manager.disconnect(ws)
