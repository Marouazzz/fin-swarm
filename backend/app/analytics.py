"""Statistiques du tableau de bord. Tout vient de la base, ou d'un test réel du contrôle automatique."""
import json
import logging
import os
import threading
import urllib.request
from typing import Any

from . import db, investigations, screening

logger = logging.getLogger("uvicorn.error")

PERIODS = 24  # le jeu de données n'a pas de dates : son horloge est découpée en périodes égales
TOP_TYPES = 5
SAMPLE_SIZE = 1500  # transactions au résultat connu, tirées au hasard (toujours les mêmes)


def overview() -> dict[str, Any]:
    with db.get_conn() as conn:
        totals = conn.execute(
            """
            SELECT count(*) AS total,
                   count(*) FILTER (WHERE label = 1) AS fraud,
                   count(*) FILTER (WHERE label = 0) AS legitimate,
                   count(*) FILTER (WHERE label = 2) AS unknown
            FROM transactions
            """
        ).fetchone()
        reviews = conn.execute(
            """
            SELECT count(*) FILTER (WHERE r.status IN ('to_review', 'waiting_client') AND r.score >= 4) AS high_risk_open,
                   COALESCE(sum(t.amount) FILTER (WHERE r.status IN ('to_review', 'waiting_client')), 0) AS held_amount
            FROM payment_reviews r JOIN transactions t USING (tx_id)
            """
        ).fetchone()
        periods = conn.execute(
            """
            SELECT min(time_step) AS start, max(time_step) AS end,
                   count(*) FILTER (WHERE label = 1) AS fraud,
                   count(*) FILTER (WHERE label = 0) AS legitimate
            FROM (SELECT time_step, label, ntile(%s) OVER (ORDER BY time_step) AS period FROM transactions) p
            GROUP BY period ORDER BY period
            """,
            (PERIODS,),
        ).fetchall()
        types = conn.execute(
            """
            SELECT tx_type, count(*) FILTER (WHERE label = 1) AS fraud,
                   count(*) FILTER (WHERE label = 0) AS legitimate
            FROM transactions WHERE label IN (0, 1)
            GROUP BY tx_type ORDER BY count(*) DESC, tx_type LIMIT %s
            """,
            (TOP_TYPES,),
        ).fetchall()
    return {**totals, **reviews, "periods": periods, "types": types}


# ---------------------------------------------------------------- qualité du contrôle

_lock = threading.Lock()
_performance: dict[str, Any] | None = None


def _measure() -> None:
    """Passe un échantillon connu dans le vrai contrôle automatique, puis compare."""
    global _performance
    try:
        with db.get_conn() as conn:
            sample = conn.execute(
                """
                SELECT t.tx_id, t.label FROM transactions t
                WHERE t.label IN (0, 1) AND NOT EXISTS (SELECT 1 FROM payment_reviews r WHERE r.tx_id = t.tx_id)
                ORDER BY md5(t.tx_id::text) LIMIT %s
                """,
                (SAMPLE_SIZE,),
            ).fetchall()
            result = dict.fromkeys(("true_positive", "false_positive", "false_negative", "true_negative"), 0)
            for row in sample:
                score = screening.analyze(conn, row["tx_id"], use_gnn=False)["score"]
                alert, fraud = score >= screening.ALERT_SCORE, row["label"] == 1
                key = ("true_" if alert == fraud else "false_") + ("positive" if alert else "negative")
                result[key] += 1
        _performance = {"state": "ready", "tested": len(sample), **result}
    except Exception:
        logger.exception("Mesure du contrôle automatique impossible")
        _performance = {"state": "failed"}


def performance() -> dict[str, Any]:
    """Démarre la mesure au premier appel, puis garde le résultat jusqu'à l'arrêt du backend."""
    global _performance
    with _lock:
        if _performance is None or _performance["state"] == "failed":
            _performance = {"state": "computing"}
            threading.Thread(target=_measure, daemon=True).start()
            return {"state": "computing"}
        return _performance


# ---------------------------------------------------------------- état des services


def _ollama_has(model: str) -> bool:
    base = os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434"
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/api/tags", timeout=3) as response:
            names = [m.get("name", "") for m in json.load(response).get("models", [])]
    except (OSError, ValueError):
        return False
    return model in names or f"{model}:latest" in names


def system_status() -> dict[str, Any]:
    investigations.add_agents_to_path()
    try:
        from tools.graph_investigator import check_gnn_health

        gnn = check_gnn_health()
    except ImportError:
        gnn = False
    provider = os.getenv("LLM_PROVIDER") or ("groq" if os.getenv("GROQ_MODEL") else "")
    model = os.getenv("LLM_MODEL") or os.getenv("GROQ_MODEL") or ""
    llm = _ollama_has(model) if provider == "ollama" else (None if provider else False)
    return {"database": db.ping(), "gnn": gnn, "llm_provider": provider, "llm_model": model, "llm": llm}
