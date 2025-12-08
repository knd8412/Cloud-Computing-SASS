from pathlib import Path
import tempfile
import logging
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, Query, Depends
from ultralytics import YOLO
from pydantic import BaseModel

from firebase_store import (
    save_output as fb_save_output,
    list_outputs as fb_list_outputs,
    update_output as fb_update_output,
    delete_output as fb_delete_output,
)

from db import save_request, get_recent_requests
from messaging import publish_detections
from auth import get_current_user


app = FastAPI(
    title="Vision Service",
    version="0.1.0",
    description="YOLO11n-based vision API that runs object detection on uploaded images."
)

logger = logging.getLogger("vision-service")

# Simple metrics
metrics = {
            "total_requests": 0,
    "total_errors": 0,
}

# Load the model once at startup
model = YOLO("yolo11n.pt")


def run_yolo_on_path(image_path: str) -> List[dict]:
    """Run YOLO on an image file path and return a list of detections."""
    results = model(image_path)
    detections: List[dict] = []

    for result in results:
        for box in result.boxes:
            cls_id = int(box.cls[0])
            class_name = result.names[cls_id]
            conf = float(box.conf[0])
            detections.append(
                {"class_name": class_name, "confidence": round(conf, 3)}
            )

    return detections

@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    """
    Return current Firebase user info for this service.
    """
    return {
        "uid": current_user.get("uid"),
        "email": current_user.get("email"),
        "firebase_claims": current_user,
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "vision-service"}

@app.get("/metrics")
def get_metrics():
    return metrics


@app.post("/predict-image")
async def predict_image(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """
    Accept an uploaded image and run YOLO11n on it.
    Returns a JSON list of detections.
    """
    # ---- monitoring: count requests ----
    metrics["total_requests"] += 1
    logger.info(
        "Received /predict-image request from %s for file %s",
        current_user.get("email"),
        file.filename,
    )

    try:
        # Read the file contents
        contents = await file.read()

        # Create a temporary file to save the image
        suffix = Path(file.filename).suffix or ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        detections = run_yolo_on_path(tmp_path)

        # Save to SQLite
        save_request(filename=file.filename, detections=detections)

        # Save to Firebase
        firebase_id = fb_save_output(filename=file.filename, detections=detections)

        # publish detections to RabbitMQ for LLM post-processing
        try:
            publish_detections(file.filename, detections)
        except Exception as e:
            # For coursework it's fine to just log and continue
            logger.warning("[vision-service] Failed to publish to RabbitMQ: %s", e)

        logger.info(
            "Finished /predict-image for %s with %d detections",
            file.filename,
            len(detections),
        )

        # ---- keep your original response structure ----
        return {
            "filename": file.filename,
            "num_detections": len(detections),
            "detections": detections,
            "firebase_id": firebase_id,
        }

    except Exception as e:
        # ---- monitoring: count errors ----
        metrics["total_errors"] += 1
        logger.exception("Error in /predict-image for %s: %s", file.filename, e)
        raise




class VisionUpdateRequest(BaseModel):
    user_notes: Optional[str] = None

    
@app.get("/history")
def get_history(limit: int = Query(50, ge=1, le=500),current_user: dict = Depends(get_current_user)):
    """
    Return up to `limit` most recent vision requests from the database.
    """
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}

@app.get("/firebase-items")
def list_firebase_items(limit: int = Query(50, ge=1, le=200),current_user: dict = Depends(get_current_user)):
    """
    List recent outputs stored in Firebase.
    """
    items = fb_list_outputs(limit=limit)
    return {"count": len(items), "items": items}


@app.put("/firebase-items/{item_id}")
def update_firebase_item(item_id: str, body: VisionUpdateRequest,current_user: dict = Depends(get_current_user)):
    """
    Update a Firebase record (e.g. add user_notes).
    """
    updates = {}
    if body.user_notes is not None:
        updates["user_notes"] = body.user_notes

    if not updates:
        return {"status": "no_fields_to_update"}

    fb_update_output(item_id, updates)
    return {"status": "updated", "id": item_id, "updates": updates}


@app.delete("/firebase-items/{item_id}")
def delete_firebase_item(item_id: str,current_user: dict = Depends(get_current_user)):
    """
    Delete a Firebase record by its ID.
    """
    fb_delete_output(item_id)
    return {"status": "deleted", "id": item_id}

