"""Temps réel : WebSocket vers le frontend + écoute des notifications PostgreSQL."""
import asyncio
import json
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Garde la liste des navigateurs connectés et leur diffuse les événements."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, event_type: str, payload: Any) -> None:
        """Envoie {type, payload} à tous les clients.

        event_type : 'transaction.created' | 'transaction.updated' | 'alert.created' | 'alert.updated'
        payload    : un modèle Pydantic de schemas.py (Transaction ou Alert)
        """
        if hasattr(payload, "model_dump"):
            payload = payload.model_dump(mode="json", by_alias=True)
        message = json.dumps({"type": event_type, "payload": payload})
        for ws in list(self._clients):
            try:
                await ws.send_text(message)
            except Exception:
                self.disconnect(ws)


manager = ConnectionManager()


async def listen_new_transactions() -> None:
    """Écoute le canal PostgreSQL 'new_transaction' (déclenché par le trigger de schema.sql).

    TODO (équipe backend) :
      1. ouvrir une connexion psycopg.AsyncConnection avec autocommit=True ;
      2. exécuter "LISTEN new_transaction" ;
      3. pour chaque notification (async for n in conn.notifies()), lancer
         pipeline.process_transaction(n.payload) ;
      4. reconnecter automatiquement si la connexion tombe.
    Cette tâche est démarrée au lancement de l'application (voir main.py).
    """
    await asyncio.sleep(0)  # à remplacer par l'implémentation
