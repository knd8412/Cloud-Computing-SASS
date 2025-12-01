"""
Simple YOLO inference script for Stage 1.

- Loads a small YOLO model from Ultralytics.
- Runs object detection on an image path given on the command line.
- Prints the detected objects and their confidence scores.
"""
from pathlib import Path
import sys
from ultralytics import YOLO


def load_model():
    """
    Load a small YOLO model.
    Ultralytics will automatically download the weights the first time.
    """
    model = YOLO("yolo11n.pt")
    return model


def predict_image(image_path: str):
    """
    Run YOLO on the given image and return a simple list of detections.
    Each detection is a dict: {"class_name": ..., "confidence": ...}
    """
    model = load_model()
    results = model(image_path)  # returns list of Results objects
    detections = []

    for result in results:
        boxes = result.boxes
        for box in boxes:
            cls_id = int(box.cls[0])
            class_name = result.names[cls_id]
            conf = float(box.conf[0])
            detections.append(
                {"class_name": class_name, "confidence": round(conf, 3)}
            )

    return detections


def main():
    if len(sys.argv) != 2:
        print("Usage: python yolo_inference.py <path_to_image>")
        sys.exit(1)

    image_path = sys.argv[1]
    if not Path(image_path).is_file():
        print(f"Error: file not found: {image_path}")
        sys.exit(1)

    dets = predict_image(image_path)
    if not dets:
        print("No objects detected.")
    else:
        print("Detections:")
        for d in dets:
            print(f"- {d['class_name']} (confidence {d['confidence']})")


if __name__ == "__main__":
    main()

