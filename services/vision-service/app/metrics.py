"""
Prometheus Metrics for Vision Service
Tracks image uploads, detections, and inference performance.
"""
from prometheus_client import Counter, Histogram

# Counter: Total images uploaded
images_uploaded = Counter(
    'vision_images_uploaded_total',
    'Total number of images uploaded to vision service'
)

# Counter: Total detections made
detections_total = Counter(
    'vision_detections_total',
    'Total number of object detections made'
)

# Histogram: YOLO inference duration
yolo_inference_duration = Histogram(
    'vision_yolo_inference_seconds',
    'Time spent running YOLO inference',
    buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0)
)

# Histogram: Request duration
request_duration = Histogram(
    'vision_request_duration_seconds',
    'Total request processing time',
    buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)
)