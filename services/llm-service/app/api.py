import logging

from fastapi import FastAPI, Query, Depends
from pydantic import BaseModel
from messaging import start_background_consumer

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
    version="0.2.0",
    description="BitNet b1.58 1-bit LLM service for efficient CPU-based inference."
)

# Logger for this service
logger = logging.getLogger("llm-service")

# Simple in-memory metrics
metrics = {
    "total_requests": 0,
    "total_errors": 0,
    "total_generations": 0,
    "total_auth_register": 0,
    "total_tokens_generated": 0,
}


class RegisterBody(BaseModel):
    email: str
    password: str


@app.on_event("startup")
def startup_event():
    try:
        start_background_consumer()
    except Exception as e:
        print(f"[llm-service] Could not start RabbitMQ consumer: {e}")
    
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
    
    try:
        start_background_consumer()
        logger.info("[llm-service] RabbitMQ background consumer started")
    except Exception as e:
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
    """
    Standard health endpoint for monitoring.
    """
    bitnet_status = test_bitnet_setup()
    return {
        "status": "ok",
        "service": "bitnet-llm-service",
        "model": "BitNet-b1.58-2B",
        "bitnet_ready": bitnet_status["status"] == "ok",
    }


@app.get("/metrics")
def get_metrics():
    """
    Expose simple in-memory metrics.
    """
    return metrics


@app.post("/generate")
def generate(
    req: GenerateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Accept a JSON body with:
    - prompt: str (required)
    - max_tokens: int (optional, default 128)
    - temperature: float (optional, default 0.7)
    - conversation_mode: bool (optional, default False)
    
    Return the BitNet model's response as JSON.
    """
    metrics["total_requests"] += 1
    metrics["total_generations"] += 1

    logger.info(
        "Received /generate request from %s with prompt length %d (max_tokens=%d, temp=%.2f, conv=%s)",
        current_user.get("email"),
        len(req.prompt) if req.prompt else 0,
        req.max_tokens,
        req.temperature,
        req.conversation_mode,
    )

    try:
        # Run BitNet inference
        response = run_bitnet_inference(
            prompt=req.prompt,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            conversation_mode=req.conversation_mode,
        )

        # Track token count (approximate based on max_tokens since BitNet doesn't return exact count)
        metrics["total_tokens_generated"] += req.max_tokens

        # Save this request in the SQLite DB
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
        metrics["total_errors"] += 1
        logger.exception("Error in /generate for user %s: %s", current_user.get("email"), e)
        raise


@app.get("/history")
def history(
    limit: int = Query(50, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
):
    """
    Return up to `limit` most recent LLM requests from the database.
    """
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
    """
    Create a new Firebase Authentication user.
    """
    metrics["total_requests"] += 1
    metrics["total_auth_register"] += 1

    logger.info("Attempting /auth/register for email=%s", body.email)

    try:
        user = create_user(body.email, body.password)
        logger.info("Successfully registered user uid=%s email=%s", user.uid, user.email)
        return {"uid": user.uid, "email": user.email}
    except Exception as e:
        metrics["total_errors"] += 1
        logger.exception("Error in /auth/register for email=%s: %s", body.email, e)
        raise


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)):
    """
    Return basic info about the currently authenticated user.
    """
    return {
        "uid": current_user.get("uid"),
        "email": current_user.get("email"),
        "firebase_claims": current_user,
    }