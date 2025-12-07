import json
import os
import threading
import time

import pika

from bitnet_inference import run_llm
from db import save_request
from firebase_store import save_output as fb_save_output

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
QUEUE_NAME = os.environ.get("RABBITMQ_QUEUE", "vision_results")


def _get_connection():
    params = pika.URLParameters(RABBITMQ_URL)
    return pika.BlockingConnection(params)


def _callback(ch, method, properties, body):
    payload = json.loads(body.decode("utf-8"))
    filename = payload.get("filename")
    detections = payload.get("detections", [])

    # Build a simple prompt based on detections
    prompt = (
        "You are describing the content of an image. "
        f"The object detector found these detections: {detections}. "
        "Write one short sentence describing the scene."
    )

    response = run_llm(prompt)

    # Reuse existing persistence
    save_request(prompt=prompt, response=response)
    fb_save_output(prompt=prompt, response=response)

    print(f"[llm-worker] Processed message for {filename}: {response}")

    ch.basic_ack(delivery_tag=method.delivery_tag)


def consume_forever():
    """
    Keep trying to connect to RabbitMQ and consume messages.
    This handles the case where RabbitMQ isn't ready yet when
    the service starts.
    """
    while True:
        try:
            print("[llm-worker] Connecting to RabbitMQ...")
            connection = _get_connection()
            channel = connection.channel()
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=_callback)

            print("[llm-worker] Waiting for messages from RabbitMQ...")
            channel.start_consuming()

        except Exception as e:
            print(f"[llm-worker] Connection error: {e}. Retrying in 5 seconds...")
            # Wait a bit before retrying
            time.sleep(5)


def start_background_consumer():
    """
    Start the RabbitMQ consumer in a background thread.
    Call this on FastAPI startup.
    """
    thread = threading.Thread(target=consume_forever, daemon=True)
    thread.start()
