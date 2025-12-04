import sqlite3
import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

# Database file will live next to this db.py
DB_PATH = Path(__file__).parent / "vision_requests.db"


def get_connection():
    # Create a new connection for each call (simple and safe)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    """Create the table if it doesn't exist."""
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                filename TEXT,
                num_detections INTEGER,
                detections_json TEXT
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_request(filename: str, detections: List[Dict[str, Any]]) -> None:
    """Insert one request row into the DB."""
    conn = get_connection()
    try:
        created_at = datetime.utcnow().isoformat()
        num_detections = len(detections)
        detections_json = json.dumps(detections)

        conn.execute(
            """
            INSERT INTO requests (created_at, filename, num_detections, detections_json)
            VALUES (?, ?, ?, ?);
            """,
            (created_at, filename, num_detections, detections_json),
        )
        conn.commit()
    finally:
        conn.close()


def get_recent_requests(limit: int = 50) -> List[Dict[str, Any]]:
    """Return the most recent requests as a list of dicts."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            SELECT id, created_at, filename, num_detections, detections_json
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
        id_, created_at, filename, num_detections, detections_json = row
        try:
            detections = json.loads(detections_json) if detections_json else []
        except json.JSONDecodeError:
            detections = []
        results.append(
            {
                "id": id_,
                "created_at": created_at,
                "filename": filename,
                "num_detections": num_detections,
                "detections": detections,
            }
        )
    return results


# Make sure DB exists when this module is imported
init_db()
