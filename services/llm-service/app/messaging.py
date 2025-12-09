import json
import logging
import os
import threading
import pika
import time

from db import save_request
from firebase_store import save_output as fb_save_output
from bitnet_inference import run_bitnet_inference

# Import shared Prometheus metrics
from metrics import messages_processed, rabbitmq_connected, generations_total

# RabbitMQ connection
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
QUEUE_NAME = "vision_results"

logger = logging.getLogger("llm-service.messaging")


def _get_connection() -> pika.BlockingConnection:
    params = pika.URLParameters(RABBITMQ_URL)
    return pika.BlockingConnection(params)


def build_simple_prompt(detections: list, filename: str) -> str:
    """
    Build a SIMPLE, SHORT prompt for BitNet 2B.
    """
    if not detections:
        return "Describe an empty scene."
    
    # Extract detected class names
    detected_names = [d.get("class_name", "object") for d in detections]
    unique_names = sorted(set(detected_names))
    objects_str = ", ".join(unique_names)
    
    # SIMPLE prompt - works with small LLMs
    prompt = f"Make a joke with: {objects_str}."
    
    return prompt


def _handle_message(body: bytes) -> None:
    """
    Parse YOLO detections from RabbitMQ and run BitNet LLM.
    """
    try:
        message = json.loads(body.decode("utf-8"))
    except Exception:
        logger.exception("Invalid JSON received from RabbitMQ")
        return

    filename = message.get("filename", "unknown")
    detections = message.get("detections", [])
    user_email = message.get("user_email", "unknown")
    
    if not detections:
        logger.warning("No detections found for '%s', skipping", filename)
        return

    logger.info(
        "Handling %d detections for '%s' from user %s",
        len(detections),
        filename,
        user_email
    )

    # Build SIMPLE prompt
    prompt = build_simple_prompt(detections, filename)
    
    logger.info("Generated prompt: %s", prompt)

    # Run BitNet LLM
    try:
        start_time = time.time()
        
        response_text = run_bitnet_inference(
            prompt=prompt,
            max_tokens=25,  # Short to prevent rambling
            temperature=0.7,
            conversation_mode=False
        )
        
        # Clean up response
        response_text = response_text.strip()
        if prompt in response_text:
            response_text = response_text.replace(prompt, "").strip()
        if ". " in response_text:
            response_text = response_text.split(". ")[0] + "."
        
        logger.info("Generated response: %s", response_text)
        
        # Update Prometheus metrics
        messages_processed.inc()
        generations_total.inc()  # ← ADDED: Track LLM generations
        
    except Exception as e:
        logger.exception("BitNet inference failed: %s", e)
        response_text = "(Error: BitNet model failed to generate text.)"

    # Prepare metadata
    metadata_dict = {
        "filename": filename,
        "detections": detections,
        "num_objects": len(detections),
        "user_email": user_email,
    }
    metadata_str = json.dumps(metadata_dict)

    # Save to SQLite
    save_request(prompt=prompt, response=response_text, metadata=metadata_str)

    # Save to Firebase
    fb_save_output(
        prompt=prompt,
        response=response_text,
        metadata=metadata_dict
    )

    logger.info("Caption successfully generated and saved for '%s'", filename)


def consume_forever() -> None:
    """Blocking consumer loop – restarted automatically by the wrapper."""
    connection = _get_connection()
    channel = connection.channel()

    channel.queue_declare(queue=QUEUE_NAME, durable=True)

    def callback(ch, method, properties, body):
        try:
            _handle_message(body)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:
            logger.exception("Error handling message; rejecting permanently")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=QUEUE_NAME, on_message_callback=callback)

    logger.info("LLM service waiting for messages on '%s'...", QUEUE_NAME)
    
    # Mark as connected in Prometheus
    rabbitmq_connected.set(1)
    
    channel.start_consuming()


def start_background_consumer() -> None:
    """
    Run RabbitMQ consumer in a background daemon thread,
    restarting automatically if RabbitMQ disconnects.
    """
    def _runner():
        while True:
            try:
                consume_forever()
            except Exception as e:
                logger.exception("RabbitMQ consumer crashed, restarting: %s", e)
                rabbitmq_connected.set(0)  # Mark as disconnected
                time.sleep(5)  # Wait before reconnecting

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    logger.info("Background RabbitMQ consumer started.")