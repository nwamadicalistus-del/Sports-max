"""
Frame-level object detection: finds people and the ball in a single frame.

Uses Ultralytics YOLOv8 (COCO-pretrained). COCO already has "person" (class 0)
and "sports ball" (class 32), so a general model gets us a working baseline
with zero custom training. For production accuracy you'd fine-tune on
basketball-specific footage (better ball detection especially — a fast-moving
ball is small and motion-blurred, which is the single hardest part of this
pipeline). That fine-tuning step is intentionally left as a TODO with a clear
seam to plug in a custom .pt weights file via config.yolo_model_path.
"""
from dataclasses import dataclass

import numpy as np
from ultralytics import YOLO

from app.config import settings

COCO_PERSON_CLASS = 0
COCO_BALL_CLASS = 32


@dataclass
class Detection:
    kind: str  # "person" | "ball"
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixel coords
    confidence: float


class Detector:
    """Thin, swappable wrapper so the rest of the pipeline never touches YOLO directly."""

    def __init__(self, model_path: str | None = None):
        self.model = YOLO(model_path or settings.yolo_model_path)

    def detect(self, frame: np.ndarray) -> list[Detection]:
        results = self.model.predict(
            frame,
            classes=[COCO_PERSON_CLASS, COCO_BALL_CLASS],
            verbose=False,
        )[0]

        detections: list[Detection] = []
        for box in results.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]

            if cls_id == COCO_PERSON_CLASS:
                if conf < settings.person_confidence_threshold:
                    continue
                detections.append(Detection("person", (x1, y1, x2, y2), conf))
            elif cls_id == COCO_BALL_CLASS:
                if conf < settings.ball_confidence_threshold:
                    continue
                detections.append(Detection("ball", (x1, y1, x2, y2), conf))

        return detections
