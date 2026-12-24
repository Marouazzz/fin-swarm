from utils.db_pool import get_connection_pool
from psycopg.rows import dict_row
from utils.exceptions import TransactionNotFoundError,DatabaseError





def  get_account_behavior(tx_id):
    try :
        target_query = """
        SELECT source_id, target_id, amount, time_step, location, tx_type 
        FROM transactions
        WHERE tx_id = %s
        """

        # Filter apply an aggregate function to compute a metric (Simple and clear than using CASE - WHEN)
        behavioral_query = """
        SELECT COUNT(*) AS tx_count,
        COALESCE(AVG(amount), 0) AS average_amount,
        COALESCE(STDDEV(amount), 0) AS std_amount,
        COALESCE(MAX(amount), 0) AS max_amount,
        COUNT(*) FILTER (WHERE ABS(time_step - %s) <= 10) AS recent_tx_count,
        COUNT(*) FILTER (WHERE target_id = %s) AS same_target_count,
        COUNT(*) FILTER (WHERE location = %s) AS same_location_count,
        COUNT(*) FILTER (WHERE tx_type = %s) AS same_type_count
        FROM transactions
        WHERE source_id = %s AND tx_id != %s
        """

        pool = get_connection_pool()
        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur :
                cur.execute(target_query,[tx_id])
                target = cur.fetchone()
                if target is None : 
                    raise TransactionNotFoundError(f"Transaction with ID  : {tx_id} doesn't exist")
                cur.execute(
                    behavioral_query,
                    [
                        target['time_step'],
                        target['target_id'],
                        target['location'],
                        target['tx_type'],
                        target['source_id'],
                        tx_id
                    ]
                )

                stats = cur.fetchone()
                # casting the metrics
                avg_amt = float(stats["average_amount"])
                std_amt = float(stats["std_amount"])
                cur_amt = float(target["amount"])
                tx_count = int(stats["tx_count"])
                # calculating the z_score
                z_score = round((cur_amt - avg_amt) / std_amt, 4) if std_amt > 0 else 0.0
                
                return {
                    "tx_id": tx_id,
                    "source_id": target["source_id"],
                    "current_amount": cur_amt,
                    "history_tx_count": tx_count,
                    "average_amount": round(avg_amt, 2),
                    "std_amount": round(std_amt, 2),
                    "max_amount": float(stats["max_amount"]),
                    "amount_z_score": z_score,
                    "recent_tx_count": int(stats["recent_tx_count"]),
                    "is_amount_spike": (tx_count > 0) and (z_score > 2.5 or cur_amt > 3 * avg_amt),
                    "is_velocity_burst": int(stats["recent_tx_count"]) >= 5,
                    "is_new_target": int(stats["same_target_count"]) == 0,
                    "is_new_location": int(stats["same_location_count"]) == 0,
                    "is_new_type": int(stats["same_type_count"]) == 0,
                }
    except TransactionNotFoundError:
        raise
    except Exception as e :
        raise DatabaseError(f"Failed to access behavioral data {e} ")    

                
                
