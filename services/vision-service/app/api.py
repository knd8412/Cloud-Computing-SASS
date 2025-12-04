from pathlib import Path
import tempfile
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, Query
from ultralytics import YOLO

from db import save_request, get_recent_requests

app = FastAPI(
    title="Vision Service",
    version="0.1.0",
    description="YOLO11n-based vision API that runs object detection on uploaded images."
)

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


@app.get("/check-up")
def check_up():
    """Simple health check."""
    return {"status": "ok"}



@app.post("/predict-image")
async def predict_image(file: UploadFile = File(...)):
    """
    Accept an uploaded image and run YOLO11n on it.
    Returns a JSON list of detections.
    """
    # Read the file contents
    contents = await file.read()

    # Create a temporary file to save the image
    suffix = Path(file.filename).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    detections = run_yolo_on_path(tmp_path)
    #save this request in the SQLite DB
    save_request(filename=file.filename, detections=detections)

    return {
        "filename": file.filename,
        "num_detections": len(detections),
        "detections": detections,
    }

@app.get("/history")
def get_history(limit: int = Query(50, ge=1, le=500)):
    """
    Return up to `limit` most recent vision requests from the database.
    """
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}

