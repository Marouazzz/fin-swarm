from psycopg.rows import dict_row
from utils.db_pool import get_connection_pool
import os 
import httpx
from utils.exceptions import TransactionNotFoundError,DatabaseError,GNNServiceError

GNN_SERVICE_URL = os.getenv("GNN_SERVICE_URL")



def get_neighbor_transactions(tx_id : int,limit : int = 50)-> dict:
    """
        Fetch a target transaction by tx_id and its closest direct neighbor transactions that are
        sharing the same source_id, target_id, location, or tx_type.
    """
    try :
        query_target_transaction = """
        SELECT tx_id, time_step, source_id, target_id, amount, location, tx_type, label
        FROM transactions
        WHERE tx_id = %s
    """
        query_get_neighbors = """
        SELECT tx_id, time_step, source_id, target_id, amount, location, tx_type, label
        FROM transactions 
        WHERE tx_id != %s 
        AND (source_id = %s OR target_id = %s OR location = %s OR tx_type = %s)
        ORDER BY ABS(time_step - %s) ASC
        LIMIT %s
    """
        pool = get_connection_pool()
        with pool.connection() as conn :
            with conn.cursor(row_factory=dict_row) as cur : 
                # get the target transaction 
                cur.execute(query_target_transaction,[tx_id])
                target_row = cur.fetchone()
                # check if this transaction exist 
                if target_row is None:
                    raise TransactionNotFoundError(f"Cannot Continue : Transaction with an id of {tx_id} doesn't exist")
                cur.execute(query_get_neighbors, [tx_id,target_row['source_id'],target_row['target_id'],target_row['location'],target_row['tx_type'],target_row['time_step'],limit])
                neighbors = cur.fetchall()
                return { 
                    "target" : target_row,
                    "neighbors" : neighbors
                }

    except TransactionNotFoundError : 
        raise
    except Exception as e :
        raise DatabaseError(f"Failed to execute the tool : {e}")



def check_gnn_health() -> bool:
    """
    Check if the GNN inference service is reachable and its model is loaded.
    """
    if not GNN_SERVICE_URL:
        raise GNNServiceError("Cannot establish a connection to gnn_service : No 'GNN_SERVICE_URL'")

    try :
        response  = httpx.get(f"{GNN_SERVICE_URL}/health",timeout=5)
        if response.status_code == 200:
            print("Connection is healthy")
            payload  = response.json()
            print(f"Model used :{payload['model_path']}")
            return True
        else :
            raise GNNServiceError(f"GNN service returned {response.status_code}")

    except GNNServiceError :
        raise
    except Exception as e :
        raise GNNServiceError(f"Cannot connect because {e}")



def call_gnn_service(target:dict,neighbors:list[dict]) -> dict: 
    """Build the local subgraph from target + neighbors and score it with gnn_service."""
    try :
        payload = {
            "target" : target,
            "neighbors" : neighbors
        }

        response = httpx.post(
            f"{GNN_SERVICE_URL}/predictions",
            json=payload,
            timeout=10
        )

        # raise an error if it occured
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise GNNServiceError(f"GNN service call failed: {e}")
