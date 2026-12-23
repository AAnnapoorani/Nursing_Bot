import os
from pathlib import Path
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

# Load environment variables from project .env
ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)
load_dotenv()

def get_connection(connect_timeout: int = 10):
    conn = psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=connect_timeout)
    register_vector(conn)
    return conn

if __name__ == "__main__":
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1, extversion FROM pg_extension WHERE extname = 'vector';")
            print("Database connection test successful:", cur.fetchone())
        conn.close()
    except Exception as e:
        print("Database connection error:", e)

