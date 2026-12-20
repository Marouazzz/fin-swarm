"""Accès à PostgreSQL (psycopg 3)."""
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row

from .config import DATABASE_URL


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Ouvre une connexion ; les lignes sont renvoyées sous forme de dict.

    Utilisation :
        with get_conn() as conn:
            rows = conn.execute("SELECT * FROM clients").fetchall()

    TODO (équipe backend) : passer à un pool (psycopg_pool.ConnectionPool) pour la performance.
    """
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def ping() -> bool:
    """Vérifie que la base répond. Utilisé par GET /api/health."""
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False
