from pathlib import Path
import tempfile
import logging
from typing import List, Optional
import threading

from fastapi import FastAPI, UploadFile, File, Query, Depends
from ultralytics import YOLO
from pydantic import BaseModel

# Prometheus imports
from prometheus_client import Counter, Gauge, start_http_server

from firebase_store import (
    save_output as fb_save_output,
    list_outputs as fb_list_outputs,
    update_output as fb_update_output,
    delete_output as fb_delete_output,
)

from db import save_request, get_recent_requests
from messaging import publish_detections
from auth import get_current_user

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(name)s %(levelname)s: %(message)s',
    handlers=[logging.StreamHandler()]
)

app = FastAPI(
    title="Vision Service",
    version="1.0.0",
    description="YOLO11n-based vision API with Prometheus monitoring"
)

logger = logging.getLogger("vision-service")

# ========================================
# PROMETHEUS METRICS DEFINITIONS
# ========================================
# Counter: Tracks total images uploaded
images_uploaded = Counter(
    'vision_images_uploaded_total',
    'Total number of images uploaded to vision service'
)

# Counter: Tracks total detections made
detections_made = Counter(
    'vision_detections_total', 
    'Total number of object detections made'
)

# Gauge: Current RabbitMQ connection status
rabbitmq_connected = Gauge(
    'vision_rabbitmq_connected',
    'RabbitMQ connection status (1=connected, 0=disconnected)'
)

# Start Prometheus metrics server on port 8002 in background thread
def start_metrics_server():
    start_http_server(8002)
    logger.info("[vision-service] Prometheus metrics server started on port 8002")

threading.Thread(target=start_metrics_server, daemon=True).start()

# ========================================
# YOLO MODEL SETUP
# ========================================
logger.info("[vision-service] Loading YOLO model...")
model = YOLO("yolo11n.pt")
logger.info("[vision-service] YOLO model loaded successfully")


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
    
    # Update Prometheus counter for detections
    detections_made.inc(len(detections))
    
    return detections


# ========================================
# API ENDPOINTS
# ========================================

@app.get("/health")
def health():
    return {
        "status": "ok", 
        "service": "vision-service",
        "model": "yolo11n",
        "model_loaded": True,
    }


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    """Return current Firebase user info for this service."""
    return {
        "uid": current_user.get("uid"),
        "email": current_user.get("email"),
        "firebase_claims": current_user,
    }


@app.post("/predict-image")
async def predict_image(
    file: UploadFile = File(...),
    send_to_llm: bool = True,
    current_user: dict = Depends(get_current_user),
):
    """
    Accept an uploaded image and run YOLO11n on it.
    Returns detection results and publishes to RabbitMQ.
    """
    # Increment Prometheus counter
    images_uploaded.inc()
    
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

        # Run YOLO detection
        detections = run_yolo_on_path(tmp_path)

        # Save to SQLite
        save_request(filename=file.filename, detections=detections)

        # Save to Firebase
        firebase_id = fb_save_output(filename=file.filename, detections=detections)

        # Publish detections to RabbitMQ for LLM post-processing
        sent_to_llm = False
        if send_to_llm and len(detections) > 0:
            try:
                sent_to_llm = publish_detections(
                    filename=file.filename,
                    detections=detections,
                    user_email=current_user.get("email"),
                    user_uid=current_user.get("uid"),
                )
                
                if sent_to_llm:
                    rabbitmq_connected.set(1)  # Mark as connected
                    logger.info(
                        "[vision-service] Sent %d detections to LLM queue",
                        len(detections)
                    )
                else:
                    rabbitmq_connected.set(0)  # Mark as disconnected
            except Exception as e:
                rabbitmq_connected.set(0)
                logger.warning("[vision-service] Failed to publish to RabbitMQ: %s", e)

        logger.info(
            "Finished /predict-image for %s with %d detections",
            file.filename,
            len(detections),
        )

        return {
            "filename": file.filename,
            "num_detections": len(detections),
            "detections": detections,
            "firebase_id": firebase_id,
            "sent_to_llm": sent_to_llm,
        }

    except Exception as e:
        logger.exception("Error in /predict-image for %s: %s", file.filename, e)
        raise


class VisionUpdateRequest(BaseModel):
    user_notes: Optional[str] = None

    
@app.get("/history")
def get_history(
    limit: int = Query(50, ge=1, le=500),
    current_user: dict = Depends(get_current_user)
):
    """Return up to `limit` most recent vision requests from the database."""
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}


@app.get("/firebase-items")
def list_firebase_items(
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user)
):
    """List recent outputs stored in Firebase."""
    items = fb_list_outputs(limit=limit)
    return {"count": len(items), "items": items}


@app.patch("/firebase-items/{item_id}")
def update_firebase_item(
    item_id: str,
    body: VisionUpdateRequest,
    current_user: dict = Depends(get_current_user)
):
    """Update a Firebase record (e.g. add user_notes)."""
    updates = {}
    if body.user_notes is not None:
        updates["user_notes"] = body.user_notes

    if not updates:
        return {"status": "no_fields_to_update"}

    fb_update_output(item_id, updates)
    return {"status": "updated", "id": item_id, "updates": updates}


@app.delete("/firebase-items/{item_id}")
def delete_firebase_item(
    item_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete a Firebase record by its ID."""
    fb_delete_output(item_id)
    return {"status": "deleted", "id": item_id}