"""
LLM Service API with HTTPS and API Key Authentication (Stage 11)
Implements secure endpoints with SSL/TLS encryption and API key validation.
"""
import ssl
import logging
import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query, Depends, Security
from pydantic import BaseModel

# Prometheus imports
from prometheus_client import start_http_server

# Import shared metrics from metrics.py
from metrics import (
    generations_total,
    tokens_generated,
    inference_duration,
    rabbitmq_connected,
    messages_processed
)

from bitnet_inference import run_bitnet_inference, test_bitnet_setup
from messaging import start_background_consumer
from db import save_request, get_recent_requests
from firebase_store import (
    save_output as fb_save_output,
    list_outputs as fb_list_outputs,
    update_output as fb_update_output,
    delete_output as fb_delete_output,
)
from auth import get_current_user, create_user
from api_auth import get_api_key, api_key_header

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(name)s %(levelname)s: %(message)s',
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger("llm-service")

# Initialize FastAPI app
app = FastAPI(
    title="LLM Service - Secure API",
    version="2.0.0 (Stage 11 - Secure)",
    description="BitNet b1.58 1-bit LLM service with HTTPS and API Key authentication"
)

# SSL Context (optional - uvicorn will handle this via CLI args)
SSL_CERT = Path("/app/cert.pem")
SSL_KEY = Path("/app/key.pem")

if SSL_CERT.exists() and SSL_KEY.exists():
    logger.info("✅ SSL certificates found")
    ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ssl_context.load_cert_chain(str(SSL_CERT), keyfile=str(SSL_KEY))
else:
    logger.warning("⚠️  SSL certificates not found - will run without HTTPS")
    ssl_context = None


# Start Prometheus metrics server on port 8003 in background thread
def start_metrics_server():
    start_http_server(8003)
    logger.info("Prometheus metrics server started on port 8003")

threading.Thread(target=start_metrics_server, daemon=True).start()


# Request/Response Models
class RegisterBody(BaseModel):
    email: str
    password: str


class GenerateRequest(BaseModel):
    prompt: str
    max_tokens: int = 128
    temperature: float = 0.7
    conversation_mode: bool = False


class LLMUpdateRequest(BaseModel):
    user_notes: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    model: str
    bitnet_ready: bool
    https_enabled: bool
    auth_enabled: bool


# ============================================================================
# Startup Event
# ============================================================================

@app.on_event("startup")
def startup_event():
    """Initialize BitNet and RabbitMQ on startup."""
    # Test BitNet setup
    logger.info("Testing BitNet setup...")
    
    try:
        bitnet_status = test_bitnet_setup()
        if bitnet_status["status"] == "ok":
            logger.info("✅ BitNet setup successful")
        else:
            logger.error("❌ BitNet setup failed: %s", bitnet_status)
    except Exception as e:
        logger.exception("Error testing BitNet setup: %s", e)
    
    # Start RabbitMQ consumer
    try:
        start_background_consumer()
        rabbitmq_connected.set(1)
        logger.info("✅ RabbitMQ background consumer started")
    except Exception as e:
        rabbitmq_connected.set(0)
        logger.error("❌ Could not start RabbitMQ consumer: %s", e)


# ============================================================================
# PUBLIC ENDPOINTS (No authentication required)
# ============================================================================

@app.get("/", response_model=HealthResponse)
async def root():
    """Public root endpoint - no authentication required"""
    bitnet_status = test_bitnet_setup()
    return {
        "status": "running",
        "service": "llm-service",
        "model": "BitNet-b1.58-2B",
        "bitnet_ready": bitnet_status["status"] == "ok",
        "https_enabled": SSL_CERT.exists(),
        "auth_enabled": True
    }


@app.get("/health", response_model=HealthResponse)
def health():
    """
    Public health check endpoint - no authentication required.
    Used by monitoring systems and load balancers.
    """
    bitnet_status = test_bitnet_setup()
    return {
        "status": "healthy",
        "service": "llm-service",
        "model": "BitNet-b1.58-2B",
        "bitnet_ready": bitnet_status["status"] == "ok",
        "https_enabled": SSL_CERT.exists(),
        "auth_enabled": True
    }


@app.get("/api/v1/public/info")
async def public_info():
    """Public endpoint showing API information"""
    return {
        "message": "LLM Service API v2.0 with Security",
        "endpoints": {
            "public": [
                "GET /",
                "GET /health",
                "GET /api/v1/public/info"
            ],
            "protected": [
                "POST /api/v1/secure/generate - Requires X-API-Key header",
                "GET /api/v1/secure/history - Requires X-API-Key header",
                "GET /api/v1/secure/firebase-items - Requires X-API-Key header"
            ]
        },
        "authentication": "API Key required for protected endpoints",
        "header_format": "X-API-Key: your-api-key-here"
    }


# ============================================================================
# PROTECTED ENDPOINTS (API Key authentication required)
# ============================================================================

@app.post("/api/v1/secure/generate")
def generate_secure(
    req: GenerateRequest,
    api_user: dict = Depends(get_api_key),
    firebase_user: dict = Depends(get_current_user)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header + Firebase token
    
    Generate text using BitNet LLM with dual authentication.
    Both API key and Firebase token are required for maximum security.
    
    Args:
        req: Generation request parameters
        api_user: Authenticated API key user (auto-injected)
        firebase_user: Authenticated Firebase user (auto-injected)
        
    Returns:
        Generated text response with metadata
    """
    logger.info(
        "Secure generation request from API user: %s, Firebase user: %s, prompt length: %d",
        api_user['user_id'],
        firebase_user.get("email"),
        len(req.prompt) if req.prompt else 0
    )

    try:
        # Track inference time
        import time
        start_time = time.time()
        
        # Run BitNet inference
        response = run_bitnet_inference(
            prompt=req.prompt,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            conversation_mode=req.conversation_mode,
        )
        
        # Record metrics
        inference_duration.observe(time.time() - start_time)
        generations_total.inc()
        tokens_generated.inc(req.max_tokens)

        # Save to SQLite DB with metadata
        metadata = f"api_user={api_user['user_id']},firebase_user={firebase_user.get('email')}"
        save_request(prompt=req.prompt, response=response, metadata=metadata)

        # Save to Firebase
        firebase_id = fb_save_output(prompt=req.prompt, response=response)

        logger.info(
            "Completed secure generation (firebase_id=%s, response_length=%d)",
            firebase_id,
            len(response)
        )

        return {
            "response": response,
            "firebase_id": firebase_id,
            "model": "BitNet-b1.58-2B",
            "max_tokens": req.max_tokens,
            "authenticated_by": {
                "api_key_user": api_user['user_id'],
                "firebase_user": firebase_user.get('email')
            }
        }

    except Exception as e:
        logger.exception("Error in secure generation: %s", e)
        raise


@app.get("/api/v1/secure/history")
def history_secure(
    limit: int = Query(50, ge=1, le=500),
    api_user: dict = Depends(get_api_key)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header
    
    Return recent LLM requests from the database.
    
    Args:
        limit: Number of recent requests to return
        api_user: Authenticated API key user (auto-injected)
        
    Returns:
        List of recent generation requests
    """
    logger.info("History request from API user: %s", api_user['user_id'])
    
    items = get_recent_requests(limit=limit)
    return {
        "count": len(items),
        "items": items,
        "requested_by": api_user['user_id']
    }


@app.get("/api/v1/secure/firebase-items")
def list_firebase_items_secure(
    limit: int = Query(50, ge=1, le=200),
    api_user: dict = Depends(get_api_key),
    firebase_user: dict = Depends(get_current_user)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header + Firebase token
    
    List items from Firestore.
    """
    logger.info(
        "Firebase items request from API user: %s, Firebase user: %s",
        api_user['user_id'],
        firebase_user.get("email")
    )
    
    items = fb_list_outputs(limit=limit)
    return {
        "count": len(items),
        "items": items,
        "requested_by": {
            "api_key_user": api_user['user_id'],
            "firebase_user": firebase_user.get('email')
        }
    }


@app.patch("/api/v1/secure/firebase-items/{item_id}")
def update_firebase_item_secure(
    item_id: str,
    body: LLMUpdateRequest,
    api_user: dict = Depends(get_api_key),
    firebase_user: dict = Depends(get_current_user)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header + Firebase token
    
    Update a Firestore item.
    """
    updates: dict = {}
    if body.user_notes is not None:
        updates["user_notes"] = body.user_notes

    if not updates:
        return {"status": "no_fields_to_update"}

    fb_update_output(item_id, updates)
    
    logger.info(
        "Updated Firebase item %s by API user: %s, Firebase user: %s",
        item_id,
        api_user['user_id'],
        firebase_user.get("email")
    )
    
    return {
        "status": "updated",
        "id": item_id,
        "updates": updates
    }


@app.delete("/api/v1/secure/firebase-items/{item_id}")
def delete_firebase_item_secure(
    item_id: str,
    api_user: dict = Depends(get_api_key),
    firebase_user: dict = Depends(get_current_user)
):
    """
    **PROTECTED ENDPOINT** - Requires valid X-API-Key header + Firebase token
    
    Delete a Firestore item.
    """
    fb_delete_output(item_id)
    
    logger.info(
        "Deleted Firebase item %s by API user: %s, Firebase user: %s",
        item_id,
        api_user['user_id'],
        firebase_user.get("email")
    )
    
    return {"status": "deleted", "id": item_id}


# ============================================================================
# LEGACY ENDPOINTS (Keep for backward compatibility - Firebase auth only)
# ============================================================================

@app.post("/generate")
def generate_legacy(
    req: GenerateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    **LEGACY ENDPOINT** - Firebase authentication only
    
    Kept for backward compatibility. New clients should use /api/v1/secure/generate
    """
    logger.warning("Legacy /generate endpoint called - recommend upgrading to /api/v1/secure/generate")
    
    try:
        import time
        start_time = time.time()
        
        response = run_bitnet_inference(
            prompt=req.prompt,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            conversation_mode=req.conversation_mode,
        )
        
        inference_duration.observe(time.time() - start_time)
        generations_total.inc()
        tokens_generated.inc(req.max_tokens)

        save_request(prompt=req.prompt, response=response)
        firebase_id = fb_save_output(prompt=req.prompt, response=response)

        return {
            "response": response,
            "firebase_id": firebase_id,
            "model": "BitNet-b1.58-2B",
            "max_tokens": req.max_tokens,
        }

    except Exception as e:
        logger.exception("Error in legacy /generate: %s", e)
        raise


@app.get("/history")
def history_legacy(
    limit: int = Query(50, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
):
    """Legacy endpoint - Firebase auth only. Use /api/v1/secure/history instead."""
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}


@app.get("/firebase-items")
def list_firebase_items_legacy(
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    """Legacy endpoint - Firebase auth only."""
    items = fb_list_outputs(limit=limit)
    return {"count": len(items), "items": items}


# ============================================================================
# Authentication Endpoints (Public for registration)
# ============================================================================

@app.post("/auth/register")
def register_user(body: RegisterBody):
    """Create a new Firebase Authentication user."""
    logger.info("Attempting /auth/register for email=%s", body.email)

    try:
        user = create_user(body.email, body.password)
        logger.info("Successfully registered user uid=%s email=%s", user.uid, user.email)
        return {"uid": user.uid, "email": user.email}
    except Exception as e:
        logger.exception("Error in /auth/register for email=%s: %s", body.email, e)
        raise


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    """Return basic info about the currently authenticated user."""
    return {
        "uid": current_user.get("uid"),
        "email": current_user.get("email"),
        "firebase_claims": current_user,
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
            port=8001,
            ssl_certfile=str(SSL_CERT),
            ssl_keyfile=str(SSL_KEY)
        )
    else:
        logger.warning("Running without HTTPS")
        uvicorn.run(app, host="0.0.0.0", port=8001)