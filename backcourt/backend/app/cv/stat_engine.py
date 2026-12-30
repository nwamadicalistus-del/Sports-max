"""
Stat inference: consumes the tracker's frame-by-frame state and derives
basketball stats and candidate events.

Honesty note on scope, because this is the part most likely to be
oversold: single-camera CV cannot referee a game. What this engine CAN do
reliably:
  - possession tracking (which tracked player is nearest the ball)
  - movement paths / distance covered / speed per player
  - rough shot-attempt detection (ball trajectory arcing toward a hoop region
    you calibrate once per court)
  - candidate flags for traveling (ball carried without dribble motion for
    too long) and contact fouls (two player boxes overlapping sharply with a
    sudden velocity spike)

All of the above are heuristics with tunable thresholds, not certainties.
Points and turnovers computed here should be treated as auto-suggested stats
a scorekeeper reviews, not final box-score truth. Fouls/traveling are ALWAYS
routed to FlaggedEvent (human review) never StatEvent (accepted truth) — see
GameSession.process_frame below.
"""
from dataclasses import dataclass, field

from app.cv.tracker import Track, centroid


@dataclass
class PossessionState:
    holder_track_id: int | None = None
    holder_since_frame: int | None = None
    last_dribble_frame: int | None = None


@dataclass
class CandidateFlag:
    event_type: str
    tracker_id: int | None
    timestamp_sec: float
    confidence: float
    reason: str


@dataclass
class CandidateStat:
    event_type: str
    tracker_id: int | None
    timestamp_sec: float
    value: float
    confidence: float


class StatEngine:
    """
    Stateful per-game engine. Feed it tracks frame-by-frame (already produced
    by Tracker.update) and it emits candidate stats/flags as they occur.
    Hoop regions are set once via `set_hoop_regions` after a short court
    calibration step (see docs — this is a one-time per-camera-angle setup).
    """

    def __init__(self, fps: float):
        self.fps = fps
        self.possession = PossessionState()
        self.hoop_regions: list[tuple[float, float, float, float]] = []  # calibrated bbox zones
        self._ball_y_history: list[float] = []  # for simple dribble/arc detection

    def set_hoop_regions(self, regions: list[tuple[float, float, float, float]]):
        self.hoop_regions = regions

    def _closest_player_to_ball(self, tracks: list[Track], ball: Track) -> Track | None:
        ball_c = centroid(ball.bbox)
        players = [t for t in tracks if t.kind == "person"]
        if not players:
            return None
        return min(
            players,
            key=lambda p: (centroid(p.bbox)[0] - ball_c[0]) ** 2 + (centroid(p.bbox)[1] - ball_c[1]) ** 2,
        )

    def process_frame(
        self, tracks: list[Track], frame_idx: int
    ) -> tuple[list[CandidateStat], list[CandidateFlag]]:
        stats: list[CandidateStat] = []
        flags: list[CandidateFlag] = []
        timestamp = frame_idx / self.fps

        balls = [t for t in tracks if t.kind == "ball"]
        if not balls:
            return stats, flags
        ball = balls[0]

        holder = self._closest_player_to_ball(tracks, ball)
        if holder is None:
            return stats, flags

        # --- Possession change detection ---
        if self.possession.holder_track_id != holder.track_id:
            self.possession.holder_track_id = holder.track_id
            self.possession.holder_since_frame = frame_idx
            self.possession.last_dribble_frame = frame_idx

        # --- Simple dribble detection: ball's vertical centroid oscillating ---
        ball_y = centroid(ball.bbox)[1]
        self._ball_y_history.append(ball_y)
        if len(self._ball_y_history) > 20:
            self._ball_y_history.pop(0)
        if len(self._ball_y_history) >= 6:
            recent = self._ball_y_history[-6:]
            # a bounce = local minimum in y (ball dips down then comes back up)
            if recent[2] < recent[0] and recent[2] < recent[-1]:
                self.possession.last_dribble_frame = frame_idx

        # --- Candidate traveling flag: held ball too long without a dribble ---
        frames_held = frame_idx - (self.possession.holder_since_frame or frame_idx)
        frames_since_dribble = frame_idx - (self.possession.last_dribble_frame or frame_idx)
        seconds_since_dribble = frames_since_dribble / self.fps
        if seconds_since_dribble > 3.0 and frames_held > self.fps * 3:
            flags.append(
                CandidateFlag(
                    event_type="possible_traveling",
                    tracker_id=holder.track_id,
                    timestamp_sec=timestamp,
                    confidence=0.4,  # heuristic, deliberately capped — needs human review
                    reason=(
                        f"Player held ball for {seconds_since_dribble:.1f}s with no detected "
                        "dribble motion. This is a heuristic guess, not a rules-verified call."
                    ),
                )
            )

        # --- Candidate contact-foul flag: sharp overlap + velocity spike between two players ---
        players = [t for t in tracks if t.kind == "person"]
        for i in range(len(players)):
            for j in range(i + 1, len(players)):
                a, b = players[i], players[j]
                overlap = _bbox_overlap_ratio(a.bbox, b.bbox)
                if overlap < 0.3:
                    continue
                va = _speed(a.velocity(self.fps))
                vb = _speed(b.velocity(self.fps))
                if max(va, vb) > 250:  # px/sec, calibration-dependent; tune per camera setup
                    flags.append(
                        CandidateFlag(
                            event_type="possible_foul_contact",
                            tracker_id=a.track_id,
                            timestamp_sec=timestamp,
                            confidence=0.3,
                            reason=(
                                f"Players (tracks {a.track_id}, {b.track_id}) overlapped "
                                f"{overlap:.0%} with a sudden speed change. Needs human review."
                            ),
                        )
                    )

        # --- Candidate shot attempt: ball entering a calibrated hoop region while descending ---
        if self.hoop_regions and len(self._ball_y_history) >= 3:
            descending = self._ball_y_history[-1] > self._ball_y_history[-3]
            for region in self.hoop_regions:
                if descending and _point_in_bbox(centroid(ball.bbox), region):
                    stats.append(
                        CandidateStat(
                            event_type="points_2",  # 3pt vs 2pt needs court-position calibration; default 2pt
                            tracker_id=holder.track_id,
                            timestamp_sec=timestamp,
                            value=2.0,
                            confidence=0.5,
                        )
                    )

        return stats, flags


def _bbox_overlap_ratio(a, b) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    smaller = min((ax2 - ax1) * (ay2 - ay1), (bx2 - bx1) * (by2 - by1))
    return inter / (smaller + 1e-6)


def _speed(v) -> float:
    return (v[0] ** 2 + v[1] ** 2) ** 0.5


def _point_in_bbox(point, bbox) -> bool:
    x, y = point
    x1, y1, x2, y2 = bbox
    return x1 <= x <= x2 and y1 <= y <= y2
