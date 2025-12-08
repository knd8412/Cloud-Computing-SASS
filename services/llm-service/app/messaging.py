import json
import logging
import os
import threading
import pika

from db import save_request
from firebase_store import save_output as fb_save_output

# RabbitMQ connection
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
QUEUE_NAME = "vision_results"

logger = logging.getLogger("llm-service.messaging")


def _get_connection() -> pika.BlockingConnection:
    params = pika.URLParameters(RABBITMQ_URL)
    return pika.BlockingConnection(params)


def _handle_message(body: bytes) -> None:
    """
    Parse YOLO detections from RabbitMQ,
    build a descriptive prompt for BitNet,
    run the LLM,
    and store the results in SQLite + Firebase.
    """
    try:
        message = json.loads(body.decode("utf-8"))
    except Exception:
        logger.exception("Invalid JSON received from RabbitMQ")
        return

    # Vision service publishes: {"filename": "...", "detections": [...]}
    filename = message.get("filename", "unknown")
    detections = message.get("detections", [])

    # Extract detected class names
    detected_names = [d.get("class_name", "object") for d in detections]
    unique_names = sorted(set(detected_names))

    if unique_names:
        objects_str = ", ".join(unique_names)
    else:
        objects_str = "no objects"

    # 🔹 Prompt for BitNet
    prompt = f"Image contains {objects_str}. Write one joke:"


    logger.info("Handling detections for '%s': %s", filename, objects_str)

    # 🔹 Run the REAL BitNet LLM
    try:
        from bitnet_inference import run_bitnet_inference
        
        response_text = run_bitnet_inference(
            prompt=prompt,
            max_tokens=25,  # Keep it short to prevent rambling
            temperature=0.7,
            conversation_mode=False
        )
        
        # Clean up response
        response_text = response_text.strip()
        
        # Remove prompt if it was repeated
        if prompt in response_text:
            response_text = response_text.replace(prompt, "").strip()
        
        # Take only first sentence if there are multiple
        if ". " in response_text:
            response_text = response_text.split(". ")[0] + "."
            
    except Exception as e:
        logger.exception("BitNet inference failed: %s", e)
        response_text = "(Error: BitNet model failed to generate text.)"

    # 🔹 Save to SQLite
    save_request(prompt=prompt, response=response_text)

    # 🔹 Save to Firebase
    fb_save_output(prompt=prompt, response=response_text)

    logger.info("Caption successfully generated and saved for '%s'", filename)


def consume_forever() -> None:
    """
    Blocking consumer loop – restarted automatically by the wrapper.
    """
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

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    logger.info("Background RabbitMQ consumer started.")
