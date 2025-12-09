"""
Database operations for LLM service using SQLite.
"""
import sqlite3
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

DB_PATH = Path(__file__).parent / "llm_requests.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                prompt TEXT,
                response TEXT
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_request(prompt: str, response: str, metadata: str = None) -> None:
    """
    Save a request to the database.
    
    Args:
        prompt: The input prompt
        response: The generated response
        metadata: Optional metadata (currently not stored but accepted for compatibility)
    """
    conn = get_connection()
    try:
        created_at = datetime.utcnow().isoformat()
        conn.execute(
            """
            INSERT INTO requests (created_at, prompt, response)
            VALUES (?, ?, ?);
            """,
            (created_at, prompt, response),
        )
        conn.commit()
    finally:
        conn.close()


def get_recent_requests(limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            SELECT id, created_at, prompt, response
            FROM requests
            ORDER BY id DESC
            LIMIT ?;
            """,
            (limit,),
        )
        rows = cursor.fetchall()
    finally:
        conn.close()

    results: List[Dict[str, Any]] = []
    for row in rows:
        id_, created_at, prompt, response = row
        results.append(
            {
                "id": id_,
                "created_at": created_at,
                "prompt": prompt,
                "response": response,
            }
        )
    return results


init_db()