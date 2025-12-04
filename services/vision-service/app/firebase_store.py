from datetime import datetime
from typing import List, Dict, Any

import firebase_admin
from firebase_admin import credentials, firestore


def _get_db():
    """
    Initialise Firebase (if not already) and return a Firestore client.
    Looks for firebase-key.json in the current folder.
    """
    if not firebase_admin._apps:
        cred = credentials.Certificate("firebase-key.json")
        firebase_admin.initialize_app(cred)
    return firestore.client()


def save_output(filename: str, detections: List[Dict[str, Any]]) -> str:
    """
    Save one vision prediction to Firestore.
    Returns the document ID.
    """
    db = _get_db()
    doc_ref = db.collection("vision_outputs").document()

    doc_ref.set(
        {
            "created_at": datetime.utcnow().isoformat(),
            "filename": filename,
            "num_detections": len(detections),
            "detections": detections,
        }
    )

    return doc_ref.id


def list_outputs(limit: int = 50):
    """
    Return recent outputs from Firestore.
    """
    db = _get_db()
    docs = (
        db.collection("vision_outputs")
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
        .stream()
    )

    items = []
    for d in docs:
        data = d.to_dict() or {}
        data["id"] = d.id
        items.append(data)
    return items


def update_output(doc_id: str, updates: Dict[str, Any]) -> None:
    """
    Update selected fields (e.g., user notes) of an output.
    """
    db = _get_db()
    db.collection("vision_outputs").document(doc_id).update(updates)


def delete_output(doc_id: str) -> None:
    """
    Delete one output from Firestore.
    """
    db = _get_db()
    db.collection("vision_outputs").document(doc_id).delete()
