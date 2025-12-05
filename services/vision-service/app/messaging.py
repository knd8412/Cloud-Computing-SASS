import json
import os

import pika

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
QUEUE_NAME = os.environ.get("RABBITMQ_QUEUE", "vision_results")


def _get_connection():
    params = pika.URLParameters(RABBITMQ_URL)
    return pika.BlockingConnection(params)


def publish_detections(filename: str, detections: list[dict]) -> None:
    """
    Publish YOLO detections to RabbitMQ as a JSON message.
    """
    connection = _get_connection()
    channel = connection.channel()

    # Ensure the queue exists
    channel.queue_declare(queue=QUEUE_NAME, durable=True)

    body = json.dumps({"filename": filename, "detections": detections})

    channel.basic_publish(
        exchange="",
        routing_key=QUEUE_NAME,
        body=body.encode("utf-8"),
        properties=pika.BasicProperties(delivery_mode=2),  # make message persistent
    )

    connection.close()
