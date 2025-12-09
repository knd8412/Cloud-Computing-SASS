"""
Database operations for Vision Service using SQLite.
SIMPLE VERSION - Just stores filename and JSON string.
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any

DB_FILE = "vision_requests.db"


def get_connection():
    """Get SQLite connection."""
    return sqlite3.connect(DB_FILE)


def init_db() -> None:
    """Initialize database with table."""
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                filename TEXT NOT NULL,
                detections_json TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_request(filename: str, detections: list) -> None:
    """
    Save a vision request to the database.
    
    Args:
        filename: Name of the image file
        detections: List of detection dictionaries
    """
    conn = get_connection()
    try:
        created_at = datetime.utcnow().isoformat()
        detections_json = json.dumps(detections)
        
        conn.execute(
            """
            INSERT INTO requests (created_at, filename, detections_json)
            VALUES (?, ?, ?);
            """,
            (created_at, filename, detections_json),
        )
        conn.commit()
    finally:
        conn.close()


def get_recent_requests(limit: int = 50) -> List[Dict[str, Any]]:
    """
    Retrieve the most recent vision requests from the database.
    
    Args:
        limit: Maximum number of records to return
    
    Returns:
        List of dictionaries containing request data
    """
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            SELECT id, created_at, filename, detections_json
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
        id_, created_at, filename, detections_json = row
        detections_list = json.loads(detections_json)
        results.append(
            {
                "id": id_,
                "created_at": created_at,
                "filename": filename,
                "detections": detections_list,
                "num_detections": len(detections_list)
            }
        )
    return results


# Initialize database on import
init_db()