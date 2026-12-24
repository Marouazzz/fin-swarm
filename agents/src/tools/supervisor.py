from psycopg import Error
from psycopg.rows import dict_row

from config.workflow import MAX_CYCLES
from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError, TransactionNotFoundError


# 1. Retrieve the transaction to be investigated.
# Exclude the original label to prevent data leakage.
def get_transaction(tx_id: int) -> dict:
    """Fetch a transaction to initialize an investigation."""

    query = """
        SELECT tx_id, time_step, source_id, target_id,
               amount, location, tx_type
        FROM transactions
        WHERE tx_id = %s
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (tx_id,))
                transaction = cur.fetchone()

                if transaction is None:
                    raise TransactionNotFoundError(
                        f"Transaction {tx_id} not found"
                    )

                return transaction

    except Error as e:
        raise DatabaseError(
            "Failed to retrieve transaction"
        ) from e


# 2. Create a new investigation linked to a transaction and an account.
# PostgreSQL automatically generates the UUID and initializes cycle_count.
def create_investigation(tx_id: int, account_id: str) -> dict:
    """Create a new investigation for a transaction."""

    query = """
        INSERT INTO investigations (
            target_tx_id,
            target_account_id,
            status
        )
        VALUES (%s, %s, 'running')
        RETURNING investigation_id, target_tx_id,
                  target_account_id, status, cycle_count
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (tx_id, account_id))
                investigation = cur.fetchone()

                investigation["investigation_id"] = str(
                    investigation["investigation_id"]
                )

                return investigation

    except Error as e:
        raise DatabaseError(
            "Failed to create investigation"
        ) from e


# 3. Manage the investigation lifecycle.
# Record the completion timestamp when the investigation ends.
def update_investigation_status(
    investigation_id: str, status: str
) -> dict:
    """Update the status of an existing investigation."""

    allowed_statuses = ("pending", "running", "completed", "failed")

    if status not in allowed_statuses:
        raise ValueError(f"Invalid investigation status: {status}")

    query = """
        UPDATE investigations
        SET status = %s,
            completed_at = CASE
                WHEN %s IN ('completed', 'failed') THEN NOW()
                ELSE NULL
            END
        WHERE investigation_id = %s
        RETURNING investigation_id, status, completed_at
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (status, status, investigation_id))
                result = cur.fetchone()

                if result is None:
                    raise DatabaseError("Investigation not found")

                result["investigation_id"] = str(
                    result["investigation_id"]
                )

                return result

    except Error as e:
        raise DatabaseError(
            "Failed to update investigation status"
        ) from e


# 4. Track reinvestigations requested by the Critic Agent.
# Enforce a maximum number of retries to prevent infinite loops.
def increment_cycle_count(
    investigation_id: str, max_cycles: int = MAX_CYCLES
) -> int:
    """Increment the investigation retry counter."""

    query = """
        UPDATE investigations
        SET cycle_count = cycle_count + 1
        WHERE investigation_id = %s
          AND status = 'running'
          AND cycle_count < %s
        RETURNING cycle_count
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (investigation_id, max_cycles))
                result = cur.fetchone()

                if result is None:
                    raise DatabaseError(
                        "Investigation unavailable or cycle limit reached"
                    )

                return result["cycle_count"]

    except Error as e:
        raise DatabaseError(
            "Failed to increment cycle count"
        ) from e
