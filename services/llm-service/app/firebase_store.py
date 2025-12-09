"""
Firebase Firestore operations for LLM service.
SIMPLE VERSION - Accepts optional metadata.
"""
import os
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

import firebase_admin
from firebase_admin import firestore, credentials

logger = logging.getLogger("llm-service.firebase")

# Initialize Firebase Admin SDK FIRST
FIREBASE_KEY_PATH = os.getenv("FIREBASE_KEY_PATH", "/app/firebase-key.json")

try:
    # Check if already initialized
    try:
        firebase_admin.get_app()
        logger.info("Firebase already initialized")
    except ValueError:
        # Not initialized yet, so initialize it
        cred = credentials.Certificate(FIREBASE_KEY_PATH)
        firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin SDK initialized successfully")
    
    # Now get Firestore client
    db = firestore.client()
    logger.info("Firestore client initialized successfully")
    
except Exception as e:
    logger.error("Failed to initialize Firebase/Firestore: %s", e)
    raise

COLLECTION_NAME = "llm_outputs"


def save_output(prompt: str, response: str, metadata: dict = None) -> str:
    """Save LLM output to Firestore. Metadata is optional."""
    try:
        doc_data = {
            "prompt": prompt,
            "response": response,
            "created_at": datetime.utcnow().isoformat(),
        }
        
        if metadata:
            doc_data["metadata"] = metadata
        
        doc_ref = db.collection(COLLECTION_NAME).document()
        doc_ref.set(doc_data)
        
        logger.info("Saved output to Firestore: %s", doc_ref.id)
        return doc_ref.id
        
    except Exception as e:
        logger.error("Error saving to Firestore: %s", e)
        return "error"


def list_outputs(limit: int = 50) -> List[Dict[str, Any]]:
    """List recent outputs."""
    try:
        docs = (
            db.collection(COLLECTION_NAME)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .stream()
        )
        
        results = []
        for doc in docs:
            data = doc.to_dict()
            data["id"] = doc.id
            results.append(data)
        
        return results
        
    except Exception as e:
        logger.error("Error listing outputs: %s", e)
        return []


def update_output(doc_id: str, updates: Dict[str, Any]) -> None:
    """Update a document."""
    try:
        doc_ref = db.collection(COLLECTION_NAME).document(doc_id)
        doc_ref.update(updates)
        logger.info("Updated document: %s", doc_id)
    except Exception as e:
        logger.error("Error updating document: %s", e)
        raise


def delete_output(doc_id: str) -> None:
    """Delete a document."""
    try:
        db.collection(COLLECTION_NAME).document(doc_id).delete()
        logger.info("Deleted document: %s", doc_id)
    except Exception as e:
        logger.error("Error deleting document: %s", e)
        raise