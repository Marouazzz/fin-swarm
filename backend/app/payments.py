"""Vie d'un paiement : arrivée, contrôle automatique, alerte, décision de l'analyste."""
import logging
import threading
from pathlib import Path
from typing import Any, Optional

import psycopg
from psycopg.types.json import Jsonb

from . import db, investigations, screening

logger = logging.getLogger("uvicorn.error")

DECISION_STATUS = {"approve": "approved", "block": "blocked", "request_verification": "waiting_client"}

# Niveau après enquête, sinon celui du contrôle automatique. Mêmes seuils que RISK_LEVELS (risk_rules.py).
LEVEL = """COALESCE(i.risk_level, CASE WHEN r.score >= 6 THEN 'critical' WHEN r.score >= 4 THEN 'high'
                                       WHEN r.score >= 2 THEN 'medium' WHEN r.score >= 0 THEN 'low' END)"""

SELECT_PAYMENT = f"""
    SELECT t.tx_id, t.time_step, t.source_id, t.target_id, t.amount, t.location, t.tx_type,
           r.status, COALESCE(r.is_alert, false) AS is_alert, r.score,
           COALESCE(r.reasons, '[]') AS reasons, r.created_at, r.decided_at,
           COALESCE(r.history, '[]') AS history,
           i.investigation_id::text AS investigation_id,
           i.status AS investigation_status, i.gnn_score AS fraud_probability, i.risk_level AS investigated_level,
           {LEVEL} AS risk_level
    FROM transactions t
    LEFT JOIN payment_reviews r ON r.tx_id = t.tx_id
    -- Une alerte a sa propre enquête. Pour les autres : la dernière enquête lancée à la main.
    LEFT JOIN LATERAL (
        SELECT * FROM investigations v
        WHERE CASE WHEN r.is_alert THEN v.investigation_id = r.investigation_id ELSE v.target_tx_id = t.tx_id END
        ORDER BY v.created_at DESC LIMIT 1
    ) i ON true
"""


class UnknownAccount(Exception):
    """Le compte n'existe pas, ou n'a pas le bon rôle."""


class AlreadyDecided(Exception):
    """L'alerte est déjà fermée, ou attend déjà le client."""


# ---------------------------------------------------------------- arrivée d'un paiement


def create(payment: dict[str, Any]) -> dict[str, Any]:
    """Enregistre un paiement, le contrôle, puis l'accepte ou le met en attente."""
    with db.get_conn() as conn:
        for key, role in (("source_id", "source"), ("target_id", "target")):
            if conn.execute(
                "SELECT 1 FROM accounts WHERE account_id = %s AND account_type IN (%s, 'both')",
                (payment[key], role),
            ).fetchone() is None:
                raise UnknownAccount(payment[key])
        # time_step est l'horloge du jeu de données. Le verrou évite deux paiements au même instant.
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('payments.time_step'))")
        tx_id = conn.execute(
            """
            INSERT INTO transactions (time_step, source_id, target_id, amount, location, tx_type)
            SELECT max(time_step) + 1, %(source_id)s, %(target_id)s, %(amount)s, %(location)s, %(tx_type)s
            FROM transactions
            RETURNING tx_id
            """,
            payment,
        ).fetchone()["tx_id"]
        # En attente par défaut : si le contrôle échoue, le paiement ne passe pas sans être vu.
        conn.execute(
            """
            INSERT INTO payment_reviews (tx_id, status, is_alert, score, reasons)
            VALUES (%s, 'to_review', true, 0, %s)
            """,
            (tx_id, Jsonb(["Contrôle automatique indisponible"])),
        )

    try:
        score, reasons = screening.screen(tx_id)
    except Exception:
        logger.exception("Contrôle automatique du paiement %s impossible", tx_id)
    else:
        suspect = score >= screening.ALERT_SCORE
        with db.get_conn() as conn:
            conn.execute(
                """
                UPDATE payment_reviews
                SET status = %s, is_alert = %s, score = %s, reasons = %s,
                    decided_at = CASE WHEN %s THEN NULL ELSE now() END
                WHERE tx_id = %s AND history = '[]'
                """,
                ("to_review" if suspect else "approved", suspect, score, Jsonb(reasons), suspect, tx_id),
            )
    return get(tx_id)


# ---------------------------------------------------------------- lecture


def get(tx_id: int) -> Optional[dict[str, Any]]:
    with db.get_conn() as conn:
        return conn.execute(SELECT_PAYMENT + " WHERE t.tx_id = %s", (tx_id,)).fetchone()


def list_payments(search: str, status: str, risk: str, before: Optional[int], limit: int) -> list[dict[str, Any]]:
    """Transactions, les plus récentes d'abord. `search` : un numéro ou un compte exact."""
    where, params = ["true"], []
    if search.isdigit():
        where.append("t.tx_id = %s")
        params.append(min(int(search), 2**63 - 1))
    elif search:
        where.append("(t.source_id = %s OR t.target_id = %s)")
        params += [search.upper()] * 2
    if status != "all":
        where.append("r.status = %s")
        params.append(status)
    if risk != "all":
        where.append(f"{LEVEL} = ANY(%s)")
        params.append(["high", "critical"] if risk == "high" else [risk])
    if before is not None:
        where.append("t.tx_id < %s")
        params.append(before)
    query = f"{SELECT_PAYMENT} WHERE {' AND '.join(where)} ORDER BY t.tx_id DESC LIMIT %s"
    with db.get_conn() as conn:
        return conn.execute(query, (*params, limit)).fetchall()


def list_alerts(closed: bool) -> list[dict[str, Any]]:
    """Ouvertes : les plus risquées d'abord. Fermées : les plus récentes d'abord."""
    if closed:
        end = " WHERE r.is_alert AND r.status IN ('approved', 'blocked') ORDER BY r.decided_at DESC LIMIT 200"
    else:
        end = (" WHERE r.is_alert AND r.status IN ('to_review', 'waiting_client')"
               " ORDER BY r.score DESC, r.created_at LIMIT 200")
    with db.get_conn() as conn:
        return conn.execute(SELECT_PAYMENT + end).fetchall()


def get_alert(tx_id: int) -> Optional[dict[str, Any]]:
    """Alerte, avec les habitudes de l'expéditeur avant ce paiement."""
    with db.get_conn() as conn:
        row = conn.execute(SELECT_PAYMENT + " WHERE t.tx_id = %s AND r.is_alert", (tx_id,)).fetchone()
        if row is None:
            return None
        usual = conn.execute(
            f"""
            SELECT count(*) AS sender_tx_count, avg(t.amount) AS sender_average_amount
            FROM transactions t WHERE t.source_id = %s AND t.tx_id < %s AND {screening.TRUSTED}
            """,
            (row["source_id"], tx_id),
        ).fetchone()
    return {**row, **usual}


def stats() -> dict[str, Any]:
    with db.get_conn() as conn:
        return conn.execute(
            """
            SELECT count(*) FILTER (WHERE r.created_at >= current_date) AS payments_today,
                   count(*) FILTER (WHERE r.created_at >= current_date AND NOT r.is_alert) AS auto_approved_today,
                   count(*) FILTER (WHERE r.status = 'to_review') AS to_review,
                   count(*) FILTER (WHERE r.status = 'waiting_client') AS waiting_client,
                   COALESCE(sum(t.amount) FILTER (WHERE r.status = 'blocked'), 0) AS blocked_amount,
                   count(*) FILTER (WHERE r.is_alert AND r.status = 'approved') AS false_alerts,
                   count(*) FILTER (WHERE r.status = 'blocked') AS confirmed_frauds
            FROM payment_reviews r JOIN transactions t USING (tx_id)
            """
        ).fetchone()


# ---------------------------------------------------------------- décision


def decide(tx_id: int, decision: str, comment: str, analyst: str = "") -> None:
    """Enregistre la décision. Une décision finale devient un cas connu pour les prochaines enquêtes."""
    status = DECISION_STATUS[decision]
    allowed = ["to_review"] if decision == "request_verification" else ["to_review", "waiting_client"]
    with db.get_conn() as conn:
        row = conn.execute(
            """
            UPDATE payment_reviews
            SET status = %s,
                decided_at = CASE WHEN %s = 'waiting_client' THEN NULL ELSE now() END,
                history = history || jsonb_build_array(
                    jsonb_build_object('at', now(), 'decision', %s::text, 'comment', %s::text,
                                       'analyst', %s::text))
            WHERE tx_id = %s AND is_alert AND status = ANY(%s)
            RETURNING investigation_id
            """,
            (status, status, decision, comment, analyst, tx_id, allowed),
        ).fetchone()
        if row is None:
            raise AlreadyDecided
        if row["investigation_id"]:
            conn.execute(
                "INSERT INTO audit_events (investigation_id, actor, action, details) VALUES (%s, 'analyst', %s, %s)",
                (row["investigation_id"], f"payment_{status}", Jsonb({"tx_id": tx_id, "comment": comment, "analyst": analyst})),
            )
        if decision != "request_verification":
            fraud = decision == "block"
            # Mêmes conventions que db/scripts/init_db.sh : label 1 = fraude, 0 = légitime.
            conn.execute("UPDATE transactions SET label = %s WHERE tx_id = %s", (1 if fraud else 0, tx_id))
            conn.execute(
                """
                INSERT INTO historical_cases (tx_id, pattern_summary, outcome)
                SELECT tx_id, 'Analyst decision: ' || tx_type || ' of ' || amount || ' at ' || location, %s
                FROM transactions WHERE tx_id = %s
                """,
                ("confirmed_fraud" if fraud else "false_positive", tx_id),
            )


def restart_investigation(tx_id: int) -> bool:
    """Remet l'alerte dans la file, si son enquête n'est pas en cours ou déjà réussie."""
    with db.get_conn() as conn:
        return conn.execute(
            """
            UPDATE payment_reviews r SET investigation_id = NULL
            FROM investigations i
            WHERE r.tx_id = %s AND r.status IN ('to_review', 'waiting_client')
              AND i.investigation_id = r.investigation_id AND i.status = 'failed'
            RETURNING r.tx_id
            """,
            (tx_id,),
        ).fetchone() is not None


# ---------------------------------------------------------------- simulateur


def simulator_options() -> dict[str, Any]:
    """Vrais comptes, lieux et types du jeu de données."""
    investigations.add_agents_to_path()
    from config.compliance_rules import RESTRICTED_ACCOUNTS

    def top(column: str, extra: str = "", limit: int = 15) -> list[str]:
        query = f"SELECT {column} AS v FROM transactions {extra} GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT %s"
        return [r["v"] for r in conn.execute(query, (limit,)).fetchall()]

    with db.get_conn() as conn:
        # Clients réguliers mais calmes en ce moment : un paiement habituel doit passer.
        senders = conn.execute(
            """
            WITH known AS (  -- sans les paiements du simulateur, pour garder la même liste
                SELECT * FROM transactions t
                WHERE NOT EXISTS (SELECT 1 FROM payment_reviews r WHERE r.tx_id = t.tx_id)
            )
            SELECT source_id FROM known
            WHERE source_id <> ALL(%s)
            GROUP BY source_id
            HAVING count(*) BETWEEN 20 AND 200
               AND max(time_step) < (SELECT max(time_step) FROM known) - 100
               AND avg(amount) BETWEEN 20 AND 500
            ORDER BY count(*) DESC, 1 LIMIT 15
            """,
            (list(RESTRICTED_ACCOUNTS),),
        ).fetchall()
        return {
            "senders": [r["source_id"] for r in senders],
            "targets": top("target_id"),
            "locations": top("location"),
            "types": top("tx_type"),
            "restricted_target": min(a for a in RESTRICTED_ACCOUNTS if a.startswith("T")),
        }


def sender_profile(account_id: str) -> Optional[dict[str, Any]]:
    """Habitudes d'un client, pour préparer un paiement normal ou anormal."""
    investigations.add_agents_to_path()
    from config.compliance_rules import RESTRICTED_ACCOUNTS

    restricted = list(RESTRICTED_ACCOUNTS)
    with db.get_conn() as conn:
        row = conn.execute(
            f"""
            SELECT count(*) AS tx_count, round(avg(amount)::numeric, 2) AS average_amount,
                   mode() WITHIN GROUP (ORDER BY target_id) FILTER (WHERE target_id <> ALL(%s)) AS usual_target,
                   mode() WITHIN GROUP (ORDER BY location) AS usual_location,
                   mode() WITHIN GROUP (ORDER BY tx_type) AS usual_type
            FROM transactions t WHERE t.source_id = %s AND {screening.TRUSTED}
            """,
            (restricted, account_id),
        ).fetchone()
        if not row["tx_count"] or row["usual_target"] is None:
            return None
        for name, column in (("new_target", "target_id"), ("new_location", "location"), ("new_type", "tx_type")):
            row[name] = conn.execute(
                f"""
                SELECT {column} AS v FROM transactions
                WHERE {column} <> ALL(%s)
                  AND {column} NOT IN (
                      SELECT t.{column} FROM transactions t WHERE t.source_id = %s AND {screening.TRUSTED})
                GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1
                """,
                (restricted, account_id),
            ).fetchone()["v"]
    return {"account_id": account_id, **row}


# ---------------------------------------------------------------- enquêtes automatiques


def _prepare_database() -> None:
    """Crée la table de suivi, et relance les enquêtes coupées par un arrêt du backend."""
    with db.get_conn() as conn:
        conn.execute(Path(__file__).with_name("platform.sql").read_text(encoding="utf-8"))
        conn.execute(
            """
            WITH cut AS (
                UPDATE payment_reviews r SET investigation_id = NULL
                FROM investigations i
                WHERE i.investigation_id = r.investigation_id AND i.status = 'running'
                RETURNING i.investigation_id
            )
            UPDATE investigations SET status = 'failed', completed_at = now()
            WHERE investigation_id IN (SELECT investigation_id FROM cut)
            """
        )


def _investigate_next_alert() -> None:
    """Lance les agents sur l'alerte la plus risquée qui n'a pas encore d'enquête."""
    if investigations.is_busy():
        return
    with db.get_conn() as conn:
        row = conn.execute(
            """
            SELECT tx_id FROM payment_reviews
            WHERE is_alert AND status IN ('to_review', 'waiting_client') AND investigation_id IS NULL
              AND created_at < now() - interval '2 seconds'
            ORDER BY score DESC, created_at LIMIT 1
            """
        ).fetchone()
    if row is None:
        return
    investigation_id = investigations.start(row["tx_id"])
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE payment_reviews SET investigation_id = %s WHERE tx_id = %s", (investigation_id, row["tx_id"])
        )


def _worker(stop: threading.Event) -> None:
    ready = False
    while not stop.is_set():
        pause = 2
        try:
            if not ready:
                _prepare_database()
                ready = True
            _investigate_next_alert()
        except investigations.TooManyInvestigations:
            pass
        except (psycopg.Error, investigations.AgentsUnavailable) as exc:
            logger.error("Enquêtes automatiques en pause, nouvel essai dans 15 s : %s", exc)
            pause = 15
        except Exception:
            logger.exception("Erreur dans les enquêtes automatiques")
            pause = 15
        stop.wait(pause)


def start_worker() -> threading.Event:
    """Démarre les enquêtes automatiques. L'événement renvoyé sert à les arrêter."""
    stop = threading.Event()
    threading.Thread(target=_worker, args=(stop,), daemon=True).start()
    return stop
