"""
Live tracking endpoint: the mobile/web app streams sampled camera frames
over a WebSocket while recording a game, and this endpoint returns per-frame
tracked-object positions plus any newly detected stats/flags — enough for
the client to draw a live overlay (bounding boxes, possession indicator,
running point/foul-flag count) during play, before the full high-quality
video pipeline runs on the saved recording afterward.

Frame rate note: a phone camera can easily produce far more frames than
this pipeline can process in real time on typical server hardware — the
client should only SEND already-throttled frames (see mobile app's
useLiveTracking hook, which samples at ~4-6 fps), not rely on this endpoint
to drop frames for it.
"""
import base64
import json
import uuid

import cv2
import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.cv.detector import Detector
from app.cv.tracker import Tracker
from app.cv.stat_engine import StatEngine

router = APIRouter()

# One Detector instance shared across connections (model load is expensive;
# inference calls are stateless per-frame so this is safe to share).
_shared_detector = Detector()


class LiveSession:
    def __init__(self, fps_estimate: float = 5.0):
        self.tracker = Tracker()
        self.stat_engine = StatEngine(fps=fps_estimate)
        self.frame_idx = 0


@router.websocket("/ws/live/{game_id}")
async def live_tracking_socket(websocket: WebSocket, game_id: str):
    await websocket.accept()
    session = LiveSession()

    try:
        while True:
            raw = await websocket.receive_text()
            payload = json.loads(raw)

            jpeg_bytes = base64.b64decode(payload["jpeg_base64"])
            arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is None:
                await websocket.send_json({"error": "Could not decode frame"})
                continue

            h, w = frame.shape[:2]
            detections = _shared_detector.detect(frame)
            tracks = session.tracker.update(detections, session.frame_idx)
            stats, flags = session.stat_engine.process_frame(tracks, session.frame_idx)

            objects = []
            for t in tracks:
                x1, y1, x2, y2 = t.bbox
                objects.append({
                    "tracker_id": t.track_id,
                    "kind": t.kind,
                    # normalize to 0-1 so the client can draw regardless of frame size sent
                    "bbox": [x1 / w, y1 / h, x2 / w, y2 / h],
                    "player_id": t.player_id,
                    "velocity": list(t.velocity(session.stat_engine.fps)),
                })

            await websocket.send_json({
                "game_id": game_id,
                "frame_index": session.frame_idx,
                "timestamp_sec": payload.get("timestamp_sec", session.frame_idx / session.stat_engine.fps),
                "objects": objects,
                "new_stats": [
                    {"event_type": s.event_type, "tracker_id": s.tracker_id, "value": s.value, "confidence": s.confidence}
                    for s in stats
                ],
                "new_flags": [
                    {"event_type": f.event_type, "tracker_id": f.tracker_id, "reason": f.reason, "confidence": f.confidence}
                    for f in flags
                ],
            })

            session.frame_idx += 1

    except WebSocketDisconnect:
        pass
