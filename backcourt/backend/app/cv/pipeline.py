"""
Full-video processing pipeline: reads a recorded game video end-to-end,
runs detection + tracking + identity resolution + stat inference per frame,
and returns structured results ready to persist to the DB.

This is the "process an uploaded/recorded game" path. The live/streaming
path (app/routers/live.py) reuses the same Detector/Tracker/StatEngine
classes per-frame over a WebSocket instead of iterating a file.
"""
from dataclasses import dataclass, field

import cv2
import numpy as np

from app.config import settings
from app.cv.detector import Detector
from app.cv.tracker import Tracker
from app.cv.identity import IdentityResolver, read_jersey_number
from app.cv.stat_engine import StatEngine, CandidateStat, CandidateFlag


@dataclass
class PipelineResult:
    fps: float
    duration_sec: float
    stats: list[CandidateStat] = field(default_factory=list)
    flags: list[CandidateFlag] = field(default_factory=list)
    # tracker_id -> resolved jersey number (best guess after full-video voting)
    resolved_jerseys: dict[int, int] = field(default_factory=dict)
    # tracker_id -> list of (start_sec, end_sec) intervals where this ID was on screen
    presence_intervals: dict[int, list[tuple[float, float]]] = field(default_factory=dict)


def process_video(video_path: str, hoop_regions: list[tuple[float, float, float, float]] | None = None) -> PipelineResult:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = frame_count / fps if fps else 0.0

    detector = Detector()
    tracker = Tracker()
    identity_resolver = IdentityResolver()
    stat_engine = StatEngine(fps=fps)
    if hoop_regions:
        stat_engine.set_hoop_regions(hoop_regions)

    result = PipelineResult(fps=fps, duration_sec=duration_sec)
    open_intervals: dict[int, float] = {}  # tracker_id -> start_sec of current on-screen streak

    frame_idx = 0
    sample_rate = max(1, settings.frame_sample_rate)

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % sample_rate != 0:
            frame_idx += 1
            continue

        timestamp = frame_idx / fps
        detections = detector.detect(frame)
        tracks = tracker.update(detections, frame_idx)

        # Identity resolution: OCR jersey numbers on person tracks every ~1s to save compute.
        if frame_idx % max(1, int(fps)) == 0:
            for t in tracks:
                if t.kind != "person":
                    continue
                x1, y1, x2, y2 = [max(0, int(v)) for v in t.bbox]
                crop = frame[y1:y2, x1:x2]
                if crop.size == 0:
                    continue
                read = read_jersey_number(crop)
                identity_resolver.observe(t.track_id, read)

        # Track presence intervals (for later per-player clip generation).
        seen_ids = {t.track_id for t in tracks}
        for tid in seen_ids:
            if tid not in open_intervals:
                open_intervals[tid] = timestamp
        for tid in list(open_intervals.keys()):
            if tid not in seen_ids:
                start = open_intervals.pop(tid)
                result.presence_intervals.setdefault(tid, []).append((start, timestamp))

        # Stat + flag inference for this frame.
        stats, flags = stat_engine.process_frame(tracks, frame_idx)
        result.stats.extend(stats)
        result.flags.extend(flags)

        frame_idx += 1

    # Close any intervals still open at end-of-video.
    for tid, start in open_intervals.items():
        result.presence_intervals.setdefault(tid, []).append((start, duration_sec))

    # Finalize jersey number resolution.
    for tid in result.presence_intervals:
        number, confirmed = identity_resolver.resolve(tid)
        if number is not None:
            result.resolved_jerseys[tid] = number

    cap.release()
    return result


def merge_close_intervals(intervals: list[tuple[float, float]], gap_tolerance_sec: float = 2.0):
    """Merge presence intervals that are separated by only a brief gap (e.g. a
    player briefly leaves frame or is occluded) so clips don't get needlessly
    fragmented."""
    if not intervals:
        return []
    intervals = sorted(intervals)
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        last_start, last_end = merged[-1]
        if start - last_end <= gap_tolerance_sec:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged
