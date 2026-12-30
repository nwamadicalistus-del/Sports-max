"""
Multi-object tracking: turns per-frame detections into persistent tracks with
stable IDs across frames, so "player #7's track" means the same entity from
frame to frame even through brief occlusion.

This implements a simplified SORT-style tracker (Kalman-filter-free, IOU +
centroid-distance matching with a short memory window) rather than pulling in
a full external dependency, so the whole tracking loop is auditable in one
file. For denser scenes (many players clustered near the hoop), swapping in
ByteTrack or DeepSORT would meaningfully improve ID stability — the Tracker
class below is written so that swap only touches this file.
"""
from dataclasses import dataclass, field

import numpy as np

from app.config import settings
from app.cv.detector import Detection


def iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    return inter / (area_a + area_b - inter + 1e-6)


def centroid(bbox):
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) / 2, (y1 + y2) / 2)


@dataclass
class Track:
    track_id: int
    kind: str
    bbox: tuple[float, float, float, float]
    age_frames_missing: int = 0
    history: list[tuple[float, float]] = field(default_factory=list)  # centroid history (for velocity/paths)
    last_seen_frame: int = 0
    jersey_number: int | None = None
    player_id: str | None = None  # resolved real-player identity, once known

    def velocity(self, fps: float) -> tuple[float, float]:
        if len(self.history) < 2:
            return (0.0, 0.0)
        (x0, y0), (x1, y1) = self.history[-2], self.history[-1]
        return ((x1 - x0) * fps, (y1 - y0) * fps)


class Tracker:
    def __init__(self):
        self._next_id = 1
        self.tracks: dict[int, Track] = {}

    def _new_track(self, det: Detection, frame_idx: int) -> Track:
        t = Track(track_id=self._next_id, kind=det.kind, bbox=det.bbox, last_seen_frame=frame_idx)
        t.history.append(centroid(det.bbox))
        self._next_id += 1
        self.tracks[t.track_id] = t
        return t

    def update(self, detections: list[Detection], frame_idx: int) -> list[Track]:
        """
        Match new detections to existing tracks by IOU (falling back to nearest
        centroid for fast-moving small objects like the ball, where IOU between
        consecutive frames can drop to zero). Unmatched tracks age out after
        `tracking_max_age_frames` with no match.
        """
        unmatched_dets = list(range(len(detections)))
        matched_track_ids = set()

        # Match existing tracks first, split by kind (never match a person track to a ball).
        for track in list(self.tracks.values()):
            best_score, best_det_idx = 0.0, None
            for i in unmatched_dets:
                det = detections[i]
                if det.kind != track.kind:
                    continue
                score = iou(track.bbox, det.bbox)
                if score == 0.0:
                    # fallback: inverse normalized centroid distance, for small/fast objects
                    tc, dc = centroid(track.bbox), centroid(det.bbox)
                    dist = ((tc[0] - dc[0]) ** 2 + (tc[1] - dc[1]) ** 2) ** 0.5
                    score = max(0.0, 1.0 - dist / 200.0) * 0.5  # weaker signal than real IOU
                if score > best_score:
                    best_score, best_det_idx = score, i

            if best_det_idx is not None and best_score > 0.15:
                det = detections[best_det_idx]
                track.bbox = det.bbox
                track.history.append(centroid(det.bbox))
                if len(track.history) > 150:
                    track.history.pop(0)
                track.age_frames_missing = 0
                track.last_seen_frame = frame_idx
                unmatched_dets.remove(best_det_idx)
                matched_track_ids.add(track.track_id)
            else:
                track.age_frames_missing += 1

        # Any detection left over becomes a new track.
        for i in unmatched_dets:
            self._new_track(detections[i], frame_idx)

        # Drop tracks that have aged out.
        for tid in list(self.tracks.keys()):
            if self.tracks[tid].age_frames_missing > settings.tracking_max_age_frames:
                del self.tracks[tid]

        return list(self.tracks.values())
