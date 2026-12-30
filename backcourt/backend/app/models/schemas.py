"""Pydantic schemas — API-facing request/response shapes, separate from ORM models."""
from datetime import datetime
from pydantic import BaseModel, Field


# ---------- Players ----------

class PlayerCreate(BaseModel):
    full_name: str
    jersey_number: int
    team_id: str | None = None
    position: str | None = None
    height_cm: float | None = None


class PlayerOut(BaseModel):
    id: str
    full_name: str
    jersey_number: int
    team_id: str | None
    position: str | None
    height_cm: float | None
    reference_photo_url: str | None

    class Config:
        from_attributes = True


# ---------- Teams ----------

class TeamCreate(BaseModel):
    name: str


class TeamOut(BaseModel):
    id: str
    name: str

    class Config:
        from_attributes = True


# ---------- Games ----------

class GameCreate(BaseModel):
    title: str
    venue: str | None = None
    player_ids: list[str] = Field(default_factory=list)


class GameOut(BaseModel):
    id: str
    title: str
    venue: str | None
    status: str
    raw_video_url: str | None
    raw_video_duration_sec: float | None

    class Config:
        from_attributes = True


# ---------- Stat + flagged events ----------

class StatEventOut(BaseModel):
    id: str
    player_id: str | None
    event_type: str
    value: float
    timestamp_sec: float
    confidence: float

    class Config:
        from_attributes = True


class FlaggedEventOut(BaseModel):
    id: str
    player_id: str | None
    event_type: str
    timestamp_sec: float
    confidence: float
    reason: str | None
    review_status: str

    class Config:
        from_attributes = True


class FlaggedEventReview(BaseModel):
    review_status: str  # "confirmed" | "rejected"
    reviewed_by: str


# ---------- Player clips ----------

class PlayerClipOut(BaseModel):
    id: str
    player_id: str
    clip_url: str
    start_sec: float
    end_sec: float
    clip_type: str

    class Config:
        from_attributes = True


# ---------- Live tracking (WebSocket payloads) ----------

class LiveFrameStats(BaseModel):
    """Sent from client to server: one sampled frame during a live session."""
    game_id: str
    frame_index: int
    timestamp_sec: float
    jpeg_base64: str


class LiveTrackedObject(BaseModel):
    """One tracked entity's state in a given frame, sent server -> client."""
    tracker_id: int
    kind: str  # "player" | "ball"
    bbox: list[float]  # [x1, y1, x2, y2] normalized 0-1
    jersey_number: int | None = None
    player_id: str | None = None
    velocity: list[float] | None = None  # [vx, vy] normalized/sec


class LiveFrameResult(BaseModel):
    game_id: str
    frame_index: int
    timestamp_sec: float
    objects: list[LiveTrackedObject]
    new_flags: list[FlaggedEventOut] = Field(default_factory=list)
    new_stats: list[StatEventOut] = Field(default_factory=list)
