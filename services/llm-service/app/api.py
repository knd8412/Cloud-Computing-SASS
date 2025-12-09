import logging
import threading

from fastapi import FastAPI, Query, Depends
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

# Configure logging FIRST
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(name)s %(levelname)s: %(message)s',
    handlers=[logging.StreamHandler()]
)

app = FastAPI(
    title="BitNet LLM Service",
    version="1.0.0",
    description="BitNet b1.58 1-bit LLM service with Prometheus monitoring"
)

logger = logging.getLogger("llm-service")

# Start Prometheus metrics server on port 8003 in background thread
def start_metrics_server():
    start_http_server(8003)
    logger.info("[llm-service] Prometheus metrics server started on port 8003")

threading.Thread(target=start_metrics_server, daemon=True).start()


class RegisterBody(BaseModel):
    email: str
    password: str


@app.on_event("startup")
def startup_event():
    # Test BitNet setup
    logger.info("[llm-service] Testing BitNet setup...")
    
    try:
        bitnet_status = test_bitnet_setup()
        if bitnet_status["status"] == "ok":
            logger.info("[llm-service] BitNet setup successful")
        else:
            logger.error("[llm-service] BitNet setup failed: %s", bitnet_status)
    except Exception as e:
        logger.exception("[llm-service] Error testing BitNet setup: %s", e)
    
    # Start RabbitMQ consumer
    try:
        start_background_consumer()
        rabbitmq_connected.set(1)
        logger.info("[llm-service] RabbitMQ background consumer started")
    except Exception as e:
        rabbitmq_connected.set(0)
        logger.error("[llm-service] Could not start RabbitMQ consumer: %s", e)


class GenerateRequest(BaseModel):
    prompt: str
    max_tokens: int = 128
    temperature: float = 0.7
    conversation_mode: bool = False


class LLMUpdateRequest(BaseModel):
    user_notes: str | None = None


@app.get("/health")
def health():
    """Standard health endpoint for monitoring."""
    bitnet_status = test_bitnet_setup()
    return {
        "status": "ok",
        "service": "bitnet-llm-service",
        "model": "BitNet-b1.58-2B",
        "bitnet_ready": bitnet_status["status"] == "ok",
    }


@app.post("/generate")
def generate(
    req: GenerateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Generate text using BitNet LLM with Prometheus metrics tracking.
    """
    logger.info(
        "Received /generate request from %s with prompt length %d",
        current_user.get("email"),
        len(req.prompt) if req.prompt else 0,
    )

    try:
        # Track inference time with Prometheus Histogram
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
        tokens_generated.inc(req.max_tokens)  # Approximate

        # Save to SQLite DB
        save_request(prompt=req.prompt, response=response)

        # Save to Firebase
        firebase_id = fb_save_output(prompt=req.prompt, response=response)

        logger.info(
            "Completed /generate for %s (firebase_id=%s, response_length=%d)",
            current_user.get("email"),
            firebase_id,
            len(response),
        )

        return {
            "response": response,
            "firebase_id": firebase_id,
            "model": "BitNet-b1.58-2B",
            "max_tokens": req.max_tokens,
        }

    except Exception as e:
        logger.exception("Error in /generate for user %s: %s", current_user.get("email"), e)
        raise


@app.get("/history")
def history(
    limit: int = Query(50, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
):
    """Return up to `limit` most recent LLM requests from the database."""
    items = get_recent_requests(limit=limit)
    return {"count": len(items), "items": items}


@app.get("/firebase-items")
def list_firebase_items(
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user),
):
    items = fb_list_outputs(limit=limit)
    return {"count": len(items), "items": items}


@app.patch("/firebase-items/{item_id}")
def update_firebase_item(
    item_id: str,
    body: LLMUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    updates: dict = {}
    if body.user_notes is not None:
        updates["user_notes"] = body.user_notes

    if not updates:
        return {"status": "no_fields_to_update"}

    fb_update_output(item_id, updates)
    return {"status": "updated", "id": item_id, "updates": updates}


@app.delete("/firebase-items/{item_id}")
def delete_firebase_item(
    item_id: str,
    current_user: dict = Depends(get_current_user),
):
    fb_delete_output(item_id)
    return {"status": "deleted", "id": item_id}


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