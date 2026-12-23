import os
import sys
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

from db_connection import get_connection

logger = logging.getLogger("ConversationStore")

# Bounded history window: default 8 messages (4 turns)
DEFAULT_HISTORY_LIMIT = int(os.getenv("CONVERSATION_HISTORY_LIMIT", "8"))

def init_conversation_table():
    """
    Ensure the conversation_messages table and indexes exist in PostgreSQL.
    Completely isolated from nursing_documents vector table.
    """
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS conversation_messages (
        id BIGSERIAL PRIMARY KEY,
        session_id VARCHAR(64) NOT NULL,
        role VARCHAR(16) NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_conversation_messages_session_created 
    ON conversation_messages (session_id, created_at ASC);
    """
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(create_table_sql)
        conn.commit()
        conn.close()
        logger.info("conversation_messages table and index verified in PostgreSQL.")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize conversation_messages table: {e}")
        return False


def get_recent_history(session_id: str, limit: Optional[int] = None) -> List[Dict[str, str]]:
    """
    Retrieve the most recent messages for a session in chronological order.
    Returns list of dicts: [{"role": "user"|"assistant", "content": "..."}]
    """
    if not session_id or not session_id.strip():
        return []

    if limit is None:
        limit = DEFAULT_HISTORY_LIMIT

    query_sql = """
    SELECT role, content
    FROM (
        SELECT role, content, created_at
        FROM conversation_messages
        WHERE session_id = %s
        ORDER BY created_at DESC
        LIMIT %s
    ) sub
    ORDER BY created_at ASC;
    """
    try:
        conn = get_connection(connect_timeout=3)
        with conn.cursor() as cur:
            cur.execute(query_sql, (session_id.strip(), limit))
            rows = cur.fetchall()
        conn.close()
        return [{"role": r[0], "content": r[1]} for r in rows]
    except Exception as e:
        logger.warning(f"Error fetching conversation history for session '{session_id}': {e}")
        return []


def store_message(session_id: str, role: str, content: str) -> bool:
    """
    Store a message in the conversation_messages table.
    """
    if not session_id or not session_id.strip() or not content or not content.strip():
        return False

    insert_sql = """
    INSERT INTO conversation_messages (session_id, role, content)
    VALUES (%s, %s, %s);
    """
    try:
        conn = get_connection(connect_timeout=3)
        with conn.cursor() as cur:
            cur.execute(insert_sql, (session_id.strip(), role.strip().lower(), content.strip()))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Error storing message for session '{session_id}': {e}")
        return False


def clear_session_history(session_id: str) -> bool:
    """
    Delete all stored messages for a specific session.
    """
    if not session_id or not session_id.strip():
        return False

    delete_sql = "DELETE FROM conversation_messages WHERE session_id = %s;"
    try:
        conn = get_connection(connect_timeout=3)
        with conn.cursor() as cur:
            cur.execute(delete_sql, (session_id.strip(),))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Error clearing history for session '{session_id}': {e}")
        return False

