"""
Vision Service API with HTTPS and API Key Authentication (Stage 11)
Implements secure endpoints with SSL/TLS encryption and API key validation.
"""
import ssl
from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, Security
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from ultralytics import YOLO
from datetime import datetime
import logging
import os
from pathlib import Path
from typing import Optional

# Import modules
from db import save_request, get_recent_requests
from messaging import publish_detections
from auth import get_current_user
from api_auth import get_api_key, api_key_header
from metrics import (
    images_uploaded, 
    detections_total,
    yolo_inference_duration,
    request_duration
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vision-service")

# Initialize FastAPI app
app = FastAPI(
    title="Vision Service - Secure API",
    description="YOLO11n-based object detection with HTTPS and API Key authentication",
    version="2.0.0 (Stage 11 - Secure)"
)

# Load YOLO model
MODEL_PATH = Path(__file__).parent / "yolo11n.pt"
logger.info(f"Loading YOLO model from {MODEL_PATH}")
model = YOLO(str(MODEL_PATH))
logger.info("✅ YOLO model loaded successfully")

# SSL Context (optional - uvicorn will handle this via CLI args)
# But we keep it for reference
SSL_CERT = Path("/app/cert.pem")
SSL_KEY = Path("/app/key.pem")

if SSL_CERT.exists() and SSL_KEY.exists():
    logger.info("✅ SSL certificates found")
    ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ssl_context.load_cert_chain(str(SSL_CERT), keyfile=str(SSL_KEY))
else:
    logger.warning("⚠️  SSL certificates not found - will run without HTTPS")
    ssl_context = None


# Response Models
class HealthResponse(BaseModel):
    status: str
    service: str
    model_loaded: bool
    https_enabled: bool
    auth_enabled: bool
    timestamp: str


class PredictionResponse(BaseModel):
    filename: str
    detections: list
    detection_count: int
    timestamp: str
    user: Optional[dict] = None


# ============================================================================
# PUBLIC ENDPOINTS (No authentication required)
# ============================================================================

@app.get("/", response_model=HealthResponse)
async def root():
    """Public root endpoint - no authentication required"""
    return {
        "status": "running",
        "service": "vision-service",
        "model_loaded": True,
        "https_enabled": SSL_CERT.exists(),
        "auth_enabled": True,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Public health check endpoint - no authentication required.
    Used by monitoring systems and load balancers.
    """
    return {
        "status": "healthy",
        "service": "vision-service", 
        "model_loaded": model is not None,
        "https_enabled": SSL_CERT.exists(),
        "auth_enabled": True,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/v1/public/info")
async def public_info():
    """Public endpoint showing API information"""
    return {
        "message": "Vision Service API v2.0 with Security",
        "endpoints": {
            "public": [
                "GET /",
                "GET /health", 
                "GET /api/v1/public/info"
            ],
            "protected": [
                "POST /api/v1/secure/predict - Requires X-API-Key header",
                "GET /api/v1/secure/history - Requires X-API-Key header"
            ]
        },
        "authentication": "API Key required for protected endpoints",
        "header_format": "X-API-Key: your-api-key-here"
    }


# ============================================================================
# PROTECTED ENDPOINTS (API Key authentication required)
# ============================================================================

@app.post("/api/v1/secure/predict", response_model=PredictionResponse)
async def predict_secure(
    file: UploadFile = File(...),
    user: dict = Depends(get_api_key)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header
    
    Perform object detection on uploaded image using YOLO11n.
    Results are saved to database and published to RabbitMQ.
    
    Args:
        file: Image file (JPEG, PNG)
        user: Authenticated user info (auto-injected from API key)
        
    Returns:
        PredictionResponse with detections and metadata
    """
    logger.info(f"Secure prediction request from user: {user['user_id']}")
    
    # Increment metrics
    images_uploaded.inc()
    
    # Validate file type
    if not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Please upload an image."
        )
    
    try:
        # Save uploaded file temporarily
        upload_dir = Path("/tmp/uploads")
        upload_dir.mkdir(exist_ok=True)
        file_path = upload_dir / file.filename
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        logger.info(f"Processing image: {file.filename}")
        
        # Run YOLO detection
        with yolo_inference_duration.time():
            results = model(str(file_path))
        
        # Extract detections
        detections = []
        for result in results:
            boxes = result.boxes
            for box in boxes:
                detection = {
                    "class_name": result.names[int(box.cls[0])],
                    "confidence": float(box.conf[0]),
                    "bbox": box.xyxy[0].tolist() if hasattr(box, 'xyxy') else None
                }
                detections.append(detection)
                detections_total.inc()
        
        logger.info(f"Detected {len(detections)} objects in {file.filename}")
        
        # Save to database
        save_request(filename=file.filename, detections=detections)
        
        # Publish to RabbitMQ (with user info)
        publish_detections(
            filename=file.filename,
            detections=detections,
            user_email=user.get('name', 'API User'),
            user_uid=user['user_id']
        )
        
        # Clean up
        file_path.unlink()
        
        return {
            "filename": file.filename,
            "detections": detections,
            "detection_count": len(detections),
            "timestamp": datetime.now().isoformat(),
            "user": {
                "user_id": user['user_id'],
                "name": user['name']
            }
        }
        
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/secure/history")
async def get_history_secure(
    limit: int = 10,
    user: dict = Depends(get_api_key)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header
    
    Retrieve recent detection history.
    
    Args:
        limit: Number of recent requests to return (max 100)
        user: Authenticated user info (auto-injected from API key)
        
    Returns:
        List of recent detection requests
    """
    logger.info(f"History request from user: {user['user_id']}")
    
    if limit > 100:
        limit = 100
    
    history = get_recent_requests(limit=limit)
    
    return {
        "history": history,
        "count": len(history),
        "requested_by": user['user_id'],
        "timestamp": datetime.now().isoformat()
    }


# ============================================================================
# Metrics Endpoint (Public for Prometheus scraping)
# ============================================================================

from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint - public for monitoring"""
    from fastapi.responses import Response
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ============================================================================
# Main - For local testing only (Docker uses uvicorn directly)
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    # Run with HTTPS if certificates exist
    if ssl_context:
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            ssl_certfile=str(SSL_CERT),
            ssl_keyfile=str(SSL_KEY)
        )
    else:
        logger.warning("Running without HTTPS")
        uvicorn.run(app, host="0.0.0.0", port=8000)