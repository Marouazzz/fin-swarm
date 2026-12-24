from decimal import Decimal

from psycopg import Error
from psycopg.rows import dict_row

from config.compliance_rules import TIME_WINDOW
from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError, TransactionNotFoundError

# Lists stored in PostgreSQL are capped. Totals and counts always cover everything.
MAX_LISTED = 20


def to_money(value) -> float:
    """Round an exact Decimal total only once, at the end."""
    return round(float(value), 2)


# 1. Retrieve the money flows connected to the target transaction.
def get_related_flows(tx_id: int) -> dict:
    """
    Fetch the target transaction and the flows that share its sender or receiver.

    The window is the one used by Compliance (R002/R003): the TIME_WINDOW steps
    ending at the target transaction, so no future data is used.
    The target's own label is never read. The confirmed fraud outcome of the
    other transactions comes from historical_cases.
    """
    target_query = """
        SELECT tx_id, time_step, source_id, target_id, amount::numeric AS amount
        FROM transactions
        WHERE tx_id = %s
    """
    flows_query = """
        SELECT t.tx_id, t.time_step, t.source_id, t.target_id,
               t.amount::numeric AS amount,
               EXISTS (
                   SELECT 1 FROM historical_cases hc
                   WHERE hc.tx_id = t.tx_id AND hc.outcome = 'confirmed_fraud'
               ) AS confirmed_fraud
        FROM transactions t
        WHERE t.tx_id != %s
          AND (t.source_id = %s OR t.target_id = %s)
          AND t.time_step BETWEEN %s AND %s
        ORDER BY t.time_step, t.tx_id
    """
    try:
        with get_connection_pool().connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(target_query, (tx_id,))
                target = cur.fetchone()
                if target is None:
                    raise TransactionNotFoundError(f"Transaction {tx_id} not found")

                end = target["time_step"]
                start = end - TIME_WINDOW + 1
                cur.execute(flows_query, (
                    tx_id, target["source_id"], target["target_id"], start, end,
                ))
                return {"target": target, "flows": cur.fetchall(),
                        "window": {"start": start, "end": end, "size": TIME_WINDOW}}
    except Error as e:
        raise DatabaseError("Failed to retrieve related flows") from e


# 2. Turn the flows into exposure figures. Pure Python: no database, no LLM.
def calculate_financial_impact(target: dict, flows: list[dict], window: dict) -> dict:
    """
    Calculate the exposure linked to the target transaction.

    total_exposed_amount =
        the target transaction
      + the sender's other transactions in the window
      + confirmed fraud sent to the same receiver by other senders in the window

    Ordinary payments from other senders to the receiver are reported as context
    and excluded from the total, because popular receivers have many of them.
    This is an exposure estimate, not a confirmed loss.
    """
    sender, receiver = target["source_id"], target["target_id"]

    sender_flows = [f for f in flows if f["source_id"] == sender]
    receiver_flows = [f for f in flows if f["source_id"] != sender]
    receiver_fraud = [f for f in receiver_flows if f["confirmed_fraud"]]
    sender_fraud = [f for f in sender_flows if f["confirmed_fraud"]]

    def total(rows):
        return sum((Decimal(row["amount"]) for row in rows), Decimal(0))

    # Each flow belongs to exactly one group, so nothing is counted twice.
    exposed = [target, *sender_flows, *receiver_fraud]

    # Amounts sent and received by each account inside the exposed flows.
    accounts = {}
    for flow in exposed:
        for account_id, direction in (
            (flow["source_id"], "sent"), (flow["target_id"], "received"),
        ):
            entry = accounts.setdefault(account_id, {
                "sent": Decimal(0), "received": Decimal(0), "tx_ids": set(),
            })
            entry[direction] += Decimal(flow["amount"])
            entry["tx_ids"].add(flow["tx_id"])

    fraud_senders = {f["source_id"] for f in receiver_fraud}

    def role(account_id):
        if account_id == sender:
            return "target_sender"
        if account_id == receiver:
            return "target_receiver"
        return "linked_fraud_sender" if account_id in fraud_senders else "other_receiver"

    # The two parties of the target transaction first, then the largest amounts.
    ordered = sorted(accounts, key=lambda a: (
        a != sender, a != receiver,
        -(accounts[a]["sent"] + accounts[a]["received"]), a,
    ))
    affected_accounts = [{
        "account_id": a,
        "role": role(a),
        "amount_sent": to_money(accounts[a]["sent"]),
        "amount_received": to_money(accounts[a]["received"]),
        "tx_count": len(accounts[a]["tx_ids"]),
    } for a in ordered[:MAX_LISTED]]

    related = sorted(
        [(f, "same_sender") for f in sender_flows]
        + [(f, "confirmed_fraud_to_same_receiver") for f in receiver_fraud],
        key=lambda item: (-item[0]["amount"], item[0]["tx_id"]),
    )
    related_flows = [{
        "tx_id": f["tx_id"],
        "time_step": f["time_step"],
        "source_id": f["source_id"],
        "target_id": f["target_id"],
        "amount": to_money(f["amount"]),
        "relation": relation,
        "confirmed_fraud": f["confirmed_fraud"],
    } for f, relation in related[:MAX_LISTED]]

    return {
        "tx_id": target["tx_id"],
        "window": window,
        "total_exposed_amount": to_money(total(exposed)),
        "breakdown": {
            "target_transaction": to_money(target["amount"]),
            "sender_other_transactions": to_money(total(sender_flows)),
            "confirmed_fraud_to_same_receiver": to_money(total(receiver_fraud)),
        },
        "confirmed_fraud": {
            "sender_amount": to_money(total(sender_fraud)),
            "sender_tx_count": len(sender_fraud),
            "receiver_amount": to_money(total(receiver_fraud)),
            "receiver_tx_count": len(receiver_fraud),
        },
        "affected_account_count": len(accounts),
        "affected_accounts": affected_accounts,
        "related_flow_count": len(related),
        "related_flows": related_flows,
        # Context only. Not part of the total.
        "receiver_context": {
            "other_sender_tx_count": len(receiver_flows),
            "other_sender_amount": to_money(total(receiver_flows)),
        },
        "lists_truncated": len(accounts) > MAX_LISTED or len(related) > MAX_LISTED,
    }


def get_financial_impact(tx_id: int) -> dict:
    """Retrieve the related flows and calculate the exposure."""
    data = get_related_flows(tx_id)
    return calculate_financial_impact(data["target"], data["flows"], data["window"])
