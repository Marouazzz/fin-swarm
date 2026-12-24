from psycopg import Error
from psycopg.rows import dict_row

from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError
from tools.supervisor import get_transaction
from psycopg.types.json import Jsonb

from config.compliance_rules import (
    MAX_TRANSACTION_AMOUNT,
    MAX_TRANSACTION_COUNT,
    MAX_CUMULATIVE_AMOUNT,
    TIME_WINDOW,
    RESTRICTED_ACCOUNTS,
)


# 1. Retrieve the sender's recent transaction activity.
# Calculate frequency and cumulative amount without using future data.
def get_account_activity(source_id: str, time_step: int) -> dict:
    """Retrieve account activity within a rolling time window."""

    query = """
        SELECT
            COUNT(*) AS transaction_count,
            COALESCE(SUM(amount::numeric), 0) AS cumulative_amount
        FROM transactions
        WHERE source_id = %s
          AND time_step BETWEEN %s AND %s
    """

    start_time = time_step - TIME_WINDOW + 1

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (source_id, start_time, time_step))
                activity = cur.fetchone()

                activity["cumulative_amount"] = float(
                    activity["cumulative_amount"]
                )

                return activity

    except Error as e:
        raise DatabaseError(
            "Failed to retrieve account activity"
        ) from e

# 2. Evaluate a transaction against the configured compliance rules.
# Each violation includes supporting evidence for the Critic Agent.
def evaluate_compliance(tx_id: int) -> dict:
    """Check transaction compliance against simulated banking policies."""

    # Retrieve transaction details and recent account activity.
    transaction = get_transaction(tx_id)

    activity = get_account_activity(
        transaction["source_id"],
        transaction["time_step"]
    )

    violations = []

    # R001 - Check the individual transaction amount.
    if transaction["amount"] > MAX_TRANSACTION_AMOUNT:
        violations.append({
            "rule_id": "R001",
            "description": "Transaction amount limit exceeded",
            "actual_value": transaction["amount"],
            "threshold": MAX_TRANSACTION_AMOUNT
        })

    # R002 - Check transaction frequency.
    if activity["transaction_count"] > MAX_TRANSACTION_COUNT:
        violations.append({
            "rule_id": "R002",
            "description": "Transaction frequency limit exceeded",
            "actual_value": activity["transaction_count"],
            "threshold": MAX_TRANSACTION_COUNT
        })

    # R003 - Check the cumulative transaction amount.
    if activity["cumulative_amount"] > MAX_CUMULATIVE_AMOUNT:
        violations.append({
            "rule_id": "R003",
            "description": "Cumulative amount limit exceeded",
            "actual_value": activity["cumulative_amount"],
            "threshold": MAX_CUMULATIVE_AMOUNT
        })

    # R004 - Check whether the sender or receiver is restricted.
    for account_id in [
        transaction["source_id"],
        transaction["target_id"]
    ]:
        if account_id in RESTRICTED_ACCOUNTS:
            violations.append({
                "rule_id": "R004",
                "description": "Restricted account detected",
                "account_id": account_id
            })

    # Return a structured compliance result.
    return {
        "tx_id": tx_id,
        "is_compliant": len(violations) == 0,
        "violation_count": len(violations),
        "violations": violations
    }

# 3. Store compliance findings in the shared Blackboard.
# Other agents can retrieve these findings for verification and reporting.
def save_compliance_finding(
    investigation_id: str,
    result: dict
) -> int:
    """Save compliance results and supporting evidence in PostgreSQL."""

    # Generate a human-readable summary.
    if result["is_compliant"]:
        summary = "No compliance violations detected."
    else:
        summary = (
            f"{result['violation_count']} compliance "
            "violation(s) detected."
        )

    # Prepare structured evidence for the Critic Agent.
    evidence = [{
        "tx_id": result["tx_id"],
        "is_compliant": result["is_compliant"],
        "violations": result["violations"]
    }]

    # Only save findings for the matching active investigation.
    query = """
        INSERT INTO agent_findings (
            investigation_id,
            agent_name,
            agent_group,
            summary,
            evidence_refs
        )
        SELECT
            investigation_id,
            'compliance',
            'C',
            %s,
            %s
        FROM investigations
        WHERE investigation_id = %s
          AND target_tx_id = %s
          AND status = 'running'
        RETURNING finding_id
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (
                    summary,
                    Jsonb(evidence),
                    investigation_id,
                    result["tx_id"]
                ))

                finding = cur.fetchone()

                if finding is None:
                    raise DatabaseError(
                        "No matching active investigation found"
                    )

                return finding["finding_id"]

    except Error as e:
        raise DatabaseError(
            "Failed to save compliance finding"
        ) from e