from langchain_core.tools import tool, ToolException
from psycopg.rows import dict_row
from utils.db_pool import get_connection_pool
import os 
import httpx


GNN_SERVICE_URL = os.getenv("GNN_SERVICE_URL")



@tool
def get_neighbor_transactions(tx_id : int,limit : int = 50)-> dict:
    """
        Fetch a target transaction by tx_id and its closest direct neighbor transactions that are
        sharing the same source_id, target_id, location, or tx_type.
    """
    try :
        query_target_transaction = """
        SELECT *
        FROM transactions
        WHERE tx_id = %s
    """
        query_get_neighbors = """
        SELECT * 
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
                    raise ToolException(f"Cannot Continue : Transaction with an id of {tx_id} doesn't exist")
                cur.execute(query_get_neighbors, [tx_id,target_row['source_id'],target_row['target_id'],target_row['location'],target_row['tx_type'],target_row['time_step'],limit])
                neighbors = cur.fetchall()
                return { 
                    "target" : target_row,
                    "neighbors" : neighbors
                }
    except Exception as e :
        raise ToolException(f"Failed to execute the tool : {e}")



@tool
def check_gnn_health()-> bool:
    """
    Check if the GNN inference service is reachable and its model is loaded.
    """
    if not GNN_SERVICE_URL:
        raise ToolException("Cannot establish a connection to gnn_service : No 'GNN_SERVICE_URL'")

    try :
        response  = httpx.get(f"{GNN_SERVICE_URL}/health",timeout=5)
        if response.status_code == 200:
            print("Connection is healthy")
            payload  = response.json()
            print(f"Model used :{payload['model_path']}")
            return True
        else :
            raise ToolException(f"GNN service returned {response.status_code}")
    except Exception as e :
        raise ToolException(f"Cannot connect because {e}")



@tool
def call_gnn_service(target:dict,neighbors:list[dict]) -> dict: 
    """Build the local subgraph from target + neighbors and score it with gnn_service."""
    try :

        nodes = [target] + neighbors
        num_nodes  = 1 + len(neighbors)

        # An edge is an arrow from src -> dst. Our graph is bidirectional, so we add
        # arrows both ways (target <-> each neighbor) so messages flow into node 0.
        # DGL uses two parallel lists instead of a dictionary: index k in 'edges_src'
        # pairs with index k in 'edges_dst'.
        #
        # Example with 2 neighbors (nodes 1 and 2) and target (node 0):
        #   edges_src = [0, 0,  1, 2]   
        #   edges_dst = [1, 2,  0, 0]
        # 
        # arrows: 0->1, 0->2, 1->0, 2->0

        edges_src = [0] * (num_nodes - 1) + list(range(1,num_nodes))
        # we do the opposite 
        edges_dst = list(range(1,num_nodes)) + [0] * (num_nodes - 1)

        # Those are not real data they are just synthetic for test real data should be extracted via a feature engineering process

        node_features = [[float(n.get("amount", 0.0))] + [0.0] * 125 for n in nodes]
        cat_features = [[0, 0, 0] for _ in nodes]
        neigh_features = [[0.0] * 6 for _ in nodes]
        labels = [int(n.get("label", 2)) for n in nodes]


        payload = {
            "num_nodes": num_nodes,
            "edges_src": edges_src,
            "edges_dst": edges_dst,
            "node_features": node_features,
            "cat_features": cat_features,
            "neigh_features": neigh_features,
            "labels": labels,
            "target_node_idx": 0,
        }

        response = httpx.post(
            f"{GNN_SERVICE_URL}/predict",
            json=payload,
            timeout=10
        )

        # raise an error if it occured
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise ToolException(f"GNN service call failed: {e}")
