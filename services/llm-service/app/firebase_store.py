from datetime import datetime
from typing import Dict, Any, List

import firebase_admin
from firebase_admin import credentials, firestore


def _get_db():
    if not firebase_admin._apps:
        cred = credentials.Certificate("firebase-key.json")
        firebase_admin.initialize_app(cred)
    return firestore.client()


def save_output(prompt: str, response: str) -> str:
    db = _get_db()
    doc_ref = db.collection("llm_outputs").document()

    doc_ref.set(
        {
            "created_at": datetime.utcnow().isoformat(),
            "prompt": prompt,
            "response": response,
        }
    )
    return doc_ref.id


def list_outputs(limit: int = 50) -> List[Dict[str, Any]]:
    db = _get_db()
    docs = (
        db.collection("llm_outputs")
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
        .stream()
    )

    items: List[Dict[str, Any]] = []
    for d in docs:
        data = d.to_dict() or {}
        data["id"] = d.id
        items.append(data)
    return items


def update_output(doc_id: str, updates: Dict[str, Any]) -> None:
    db = _get_db()
    db.collection("llm_outputs").document(doc_id).update(updates)


def delete_output(doc_id: str) -> None:
    db = _get_db()
    db.collection("llm_outputs").document(doc_id).delete()
