from psycopg_pool import ConnectionPool
import os
from dotenv import load_dotenv
import atexit


load_dotenv("./agents/.env")
URL = os.getenv("DATABASE_URL")
MAX_POOL = int(os.getenv("MAX_POOL", "5"))

pool = None


def get_connection_pool():
    global pool
    if not URL:
        raise RuntimeError("DATABASE_URL is not set")
    if pool is None:
        pool = ConnectionPool(
            conninfo=URL,
            open=True,
            min_size=1,
            max_size=MAX_POOL,
            check=ConnectionPool.check_connection,
            kwargs={"connect_timeout" : 5 }
        )
        atexit.register(pool.close)
    return pool