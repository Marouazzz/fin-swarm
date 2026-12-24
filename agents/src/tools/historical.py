from psycopg.rows import dict_row
from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError, TransactionNotFoundError


def get_historical_cases(tx_id: int, limit: int = 10) -> dict:
    """
    Search historical_cases for past labeled transactions matching the target's
    tx_type or location within a similar amount range (0.5x to 1.5x).
    """
    try:
        target_query = """
        SELECT tx_id, amount, location, tx_type
        FROM transactions
        WHERE tx_id = %s
        """

        history_query = """
        SELECT hc.case_id,hc.tx_id,hc.pattern_summary,hc.outcome,t.amount,t.location,t.tx_type
        FROM historical_cases hc
        JOIN transactions t ON hc.tx_id = t.tx_id
        WHERE t.tx_id != %s  AND (t.tx_type = %s OR t.location = %s)  AND t.amount BETWEEN %s AND %s
        ORDER BY ABS(t.amount - %s) ASC
        LIMIT %s
        """

        pool = get_connection_pool()
        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(target_query, [tx_id])
                target = cur.fetchone()
                if target is None:
                    raise TransactionNotFoundError(f"Transaction with ID {tx_id} doesn't exist")

                amt = float(target["amount"])
                cur.execute(
                    history_query,
                    [
                        tx_id,
                        target["tx_type"],
                        target["location"],
                        amt * 0.5,
                        amt * 1.5,
                        amt,
                        limit,
                    ],
                )
                cases = cur.fetchall()

        fraud_count = sum(1 for c in cases if c["outcome"] == "confirmed_fraud")
        legit_count = sum(1 for c in cases if c["outcome"] == "legitimate")
        fp_count = sum(1 for c in cases if c["outcome"] == "false_positive")

        return {
            "tx_id": tx_id,
            "total_similar_cases": len(cases),
            "confirmed_fraud_count": fraud_count,
            "legitimate_count": legit_count,
            "false_positive_count": fp_count,
            "cases": cases,
        }

    except TransactionNotFoundError:
        raise
    except Exception as e:
        raise DatabaseError(f"Failed to fetch historical cases: {e}")