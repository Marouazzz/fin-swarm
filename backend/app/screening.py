"""Contrôle automatique d'un nouveau paiement, en moins d'une seconde et sans LLM.

Il réutilise les règles et les points des agents (agents/src/config/risk_rules.py) :
conformité, comportement habituel de l'expéditeur et, s'il est démarré, le modèle GNN.
L'enquête complète vient ensuite, seulement pour les paiements suspects.
"""
import logging

from . import db
from .investigations import add_agents_to_path

logger = logging.getLogger("uvicorn.error")

# À partir de 2 points (risque moyen), le paiement est mis en attente et une alerte est créée.
ALERT_SCORE = 2

# Il faut assez de paiements connus pour dire qu'un client change ses habitudes.
MIN_KNOWN_PAYMENTS = 5

# Les paiements suspects ou bloqués ne font pas partie des habitudes d'un client.
# Sinon, une première fraude rendrait la suivante « normale ». (t = transactions)
TRUSTED = """
    NOT EXISTS (SELECT 1 FROM payment_reviews x WHERE x.tx_id = t.tx_id AND x.status <> 'approved')
"""


def _behavior(conn, tx_id: int) -> dict:
    """Mêmes signaux que l'agent de comportement, mais comparés aux paiements de confiance."""
    row = conn.execute(
        f"""
        SELECT p.amount AS current_amount, h.*,
               (SELECT count(*) FROM transactions r
                WHERE r.source_id = p.source_id AND r.tx_id <> p.tx_id
                  AND abs(r.time_step - p.time_step) <= 10) AS recent_tx_count
        FROM transactions p
        CROSS JOIN LATERAL (
            SELECT count(*) AS history_tx_count,
                   COALESCE(avg(t.amount), 0) AS average_amount,
                   COALESCE(stddev(t.amount), 0) AS std_amount,
                   count(*) FILTER (WHERE t.target_id = p.target_id) = 0 AS is_new_target,
                   count(*) FILTER (WHERE t.location = p.location) = 0 AS is_new_location,
                   count(*) FILTER (WHERE t.tx_type = p.tx_type) = 0 AS is_new_type
            FROM transactions t
            WHERE t.source_id = p.source_id AND t.tx_id <> p.tx_id AND {TRUSTED}
        ) h
        WHERE p.tx_id = %s
        """,
        (tx_id,),
    ).fetchone()
    excess = row["current_amount"] - row["average_amount"]
    row["is_amount_spike"] = row["history_tx_count"] > 0 and (
        (row["std_amount"] > 0 and excess / row["std_amount"] > 2.5)
        or row["current_amount"] > 3 * row["average_amount"]
    )
    row["is_velocity_burst"] = row["recent_tx_count"] >= 5
    return row


def _gnn_prediction(tx_id: int) -> dict | None:
    """Probabilité de fraude du GNN, ou None s'il est éteint ou en erreur."""
    from tools.graph_investigator import call_gnn_service, check_gnn_health, get_neighbor_transactions

    if not check_gnn_health():
        return None
    try:
        data = get_neighbor_transactions(tx_id)
        # label 2 = inconnu. Le modèle ne doit pas recevoir la réponse d'une ancienne transaction.
        prediction = call_gnn_service({**data["target"], "label": 2}, data["neighbors"])
        return {"fraud_probability": round(float(prediction["fraud_probability"]), 4)}
    except Exception:
        logger.exception("GNN ignoré pour le contrôle du paiement %s", tx_id)
        return None


def _hijack_reason(behavior: dict) -> str | None:
    """Compte piraté : tout est nouveau pour ce client, et le montant ou le rythme est anormal."""
    all_new = behavior["is_new_target"] and behavior["is_new_location"] and behavior["is_new_type"]
    signs = []
    if behavior["is_amount_spike"]:
        multiple = behavior["current_amount"] / max(behavior["average_amount"], 0.01)
        signs.append(f"montant {multiple:.0f} fois supérieur à la moyenne du client")
    if behavior["is_velocity_burst"]:
        signs.append("paiements très rapprochés")
    if not all_new or not signs or behavior["history_tx_count"] < MIN_KNOWN_PAYMENTS:
        return None
    return (
        f"Suspicion de compte piraté : {' et '.join(signs)}, "
        "vers un destinataire, un lieu et un type jamais utilisés"
    )


def analyze(conn, tx_id: int, use_gnn: bool = True) -> dict:
    """Score d'une transaction, facteurs de risque et valeurs utilisées. N'écrit rien."""
    add_agents_to_path()
    from tools.compliance import evaluate_compliance
    from tools.report import assess_risk

    features = _behavior(conn, tx_id)
    findings = {
        "compliance": {"evidence_refs": [evaluate_compliance(tx_id)]},
        "behavioral_analyst": {"evidence_refs": [{"flags": [k for k, v in features.items() if v is True]}]},
    }
    # Les fraudes liées ne sont pas cherchées ici : c'est le travail de l'enquête.
    impact = {
        "breakdown": {"target_transaction": features["current_amount"]},
        "confirmed_fraud": {"sender_tx_count": 0, "receiver_tx_count": 0},
    }
    prediction = _gnn_prediction(tx_id) if use_gnn else None
    risk = assess_risk(findings, prediction, impact, validated=True)
    # La raison la plus grave d'abord.
    return {
        "score": risk["score"],
        "level": risk["level"],
        "factors": sorted(risk["factors"], key=lambda f: -f["points"]),
        "features": features,
        "fraud_probability": prediction["fraud_probability"] if prediction else None,
        "hijack_reason": _hijack_reason(features),
    }


def screen(tx_id: int) -> tuple[int, list[str]]:
    """Renvoie le score du paiement et ses raisons, en français."""
    with db.get_conn() as conn:
        result = analyze(conn, tx_id)
    reasons = result["factors"]
    if result["hijack_reason"]:
        # Le soupçon de piratage résume les signaux de comportement.
        reasons = [f for f in reasons if f["source"] != "behavioral_analyst"]
    return result["score"], [r for r in [result["hijack_reason"]] if r] + [f["reason"] for f in reasons]
