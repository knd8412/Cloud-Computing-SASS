# services/vision-service/app/messaging.py
import json
import logging
import os

import pika

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
QUEUE_NAME = "vision_results"

logger = logging.getLogger("vision-service.messaging")


def _get_connection() -> pika.BlockingConnection:
    """Create a blocking connection to RabbitMQ using URL from env or default."""
    params = pika.URLParameters(RABBITMQ_URL)
    return pika.BlockingConnection(params)


def publish_detections(image_filename: str, detections: list[dict]) -> None:
    """
    Publish detection results to RabbitMQ so that the LLM service can consume them.

    The message body is JSON:
    {
      "image_filename": "<original filename>",
      "detections": [
        {"class_name": "...", "confidence": 0.97},
        ...
      ]
    }
    """
    # Make sure everything is JSON-serialisable
    serialised: list[dict] = []
    for det in detections:
        serialised.append(
            {
                "class_name": str(det.get("class_name", "")),
                "confidence": float(det.get("confidence", 0.0)),
            }
        )

    payload = {
        "image_filename": image_filename,
        "detections": serialised,
    }

    connection = None
    try:
        connection = _get_connection()
        channel = connection.channel()

        # Ensure the queue exists and is durable
        channel.queue_declare(queue=QUEUE_NAME, durable=True)

        body = json.dumps(payload).encode("utf-8")
        channel.basic_publish(
            exchange="",
            routing_key=QUEUE_NAME,
            body=body,
            properties=pika.BasicProperties(
                delivery_mode=2  # make message persistent
            ),
        )
        logger.info("Published YOLO detections to queue '%s' for %s", QUEUE_NAME, image_filename)
    except Exception:
        logger.exception("Failed to publish detections to RabbitMQ")
    finally:
        if connection is not None:
            connection.close()
