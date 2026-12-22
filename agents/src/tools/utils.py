from langchain_core.tools import tool, ToolException
from utils.db_pool import get_connection_pool
from psycopg import OperationalError
import os


@tool
def check_connection() -> bool: 
    """Test PostgreSQL connection """
    try  : 
        pool  = get_connection_pool()
        with pool.connection() as conn:
            with conn.cursor() as curs:
                curs.execute("SELECT 1")
                return curs.fetchone() == (1,)
    except (OperationalError,Exception) as e:
        raise ToolException(f"Connection failed because of  {e}")
                    