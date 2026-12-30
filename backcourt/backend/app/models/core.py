"""
Core entities: organizations aren't modeled yet (single-tenant to start) —
Team -> Player -> Game -> GameParticipant is the backbone.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Integer, Float, Text, Boolean
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.session import Base


def gen_uuid():
    return str(uuid.uuid4())


class Team(Base):
    __tablename__ = "teams"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    players = relationship("Player", back_populates="team", cascade="all, delete-orphan")


class Player(Base):
    __tablename__ = "players"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    team_id = Column(UUID(as_uuid=False), ForeignKey("teams.id"), nullable=True)

    full_name = Column(String, nullable=False)
    jersey_number = Column(Integer, nullable=False)
    position = Column(String, nullable=True)  # e.g. "PG", "C"
    height_cm = Column(Float, nullable=True)
    date_of_birth = Column(DateTime, nullable=True)

    # Reference photo/embedding used for re-identification across clips.
    reference_photo_url = Column(String, nullable=True)
    appearance_embedding = Column(Text, nullable=True)  # JSON-encoded float vector, nullable until computed

    created_at = Column(DateTime, default=datetime.utcnow)

    team = relationship("Team", back_populates="players")
    game_participations = relationship("GameParticipant", back_populates="player")


class Game(Base):
    __tablename__ = "games"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    title = Column(String, nullable=False)
    venue = Column(String, nullable=True)
    scheduled_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="scheduled")  # scheduled | recording | processing | completed

    # source video, once uploaded/recorded
    raw_video_url = Column(String, nullable=True)
    raw_video_duration_sec = Column(Float, nullable=True)
    court_calibration = Column(Text, nullable=True)  # JSON: homography points for court-space mapping

    created_at = Column(DateTime, default=datetime.utcnow)

    participants = relationship("GameParticipant", back_populates="game", cascade="all, delete-orphan")
    stat_events = relationship("StatEvent", back_populates="game", cascade="all, delete-orphan")
    flagged_events = relationship("FlaggedEvent", back_populates="game", cascade="all, delete-orphan")
    player_clips = relationship("PlayerClip", back_populates="game", cascade="all, delete-orphan")


class GameParticipant(Base):
    """A player's participation in a specific game, and their in-game tracking ID."""
    __tablename__ = "game_participants"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    game_id = Column(UUID(as_uuid=False), ForeignKey("games.id"), nullable=False)
    player_id = Column(UUID(as_uuid=False), ForeignKey("players.id"), nullable=False)

    # The tracker assigns numeric IDs per video; this links a tracker ID to a real player
    # once re-identification (jersey OCR + embedding match) resolves it, or a human confirms it.
    tracker_id = Column(Integer, nullable=True)
    identity_confirmed = Column(Boolean, default=False)

    game = relationship("Game", back_populates="participants")
    player = relationship("Player", back_populates="game_participations")


class StatEvent(Base):
    """
    A single computed stat event: a made shot, a rebound, a turnover, a pass, etc.
    Anything derived confidently from tracked positions/motion goes here.
    """
    __tablename__ = "stat_events"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    game_id = Column(UUID(as_uuid=False), ForeignKey("games.id"), nullable=False)
    player_id = Column(UUID(as_uuid=False), ForeignKey("players.id"), nullable=True)

    event_type = Column(String, nullable=False)  # "points_2", "points_3", "rebound", "turnover", "assist"
    value = Column(Float, default=1.0)
    timestamp_sec = Column(Float, nullable=False)  # position in raw_video
    confidence = Column(Float, default=1.0)
    metadata_json = Column(Text, nullable=True)

    game = relationship("Game", back_populates="stat_events")


class FlaggedEvent(Base):
    """
    A CANDIDATE event that requires human confirmation — traveling, fouls, contact,
    out-of-bounds, etc. The CV pipeline can flag these with a confidence score and a
    reason, but does not treat them as authoritative stats until reviewed.
    """
    __tablename__ = "flagged_events"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    game_id = Column(UUID(as_uuid=False), ForeignKey("games.id"), nullable=False)
    player_id = Column(UUID(as_uuid=False), ForeignKey("players.id"), nullable=True)

    event_type = Column(String, nullable=False)  # "possible_traveling", "possible_foul_contact", "possible_out_of_bounds"
    timestamp_sec = Column(Float, nullable=False)
    confidence = Column(Float, default=0.5)
    reason = Column(Text, nullable=True)  # human-readable explanation of what triggered the flag

    review_status = Column(String, default="pending")  # pending | confirmed | rejected
    reviewed_by = Column(String, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    game = relationship("Game", back_populates="flagged_events")


class PlayerClip(Base):
    """A generated video clip isolating a specific player's segments within a game."""
    __tablename__ = "player_clips"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    game_id = Column(UUID(as_uuid=False), ForeignKey("games.id"), nullable=False)
    player_id = Column(UUID(as_uuid=False), ForeignKey("players.id"), nullable=False)

    clip_url = Column(String, nullable=False)
    start_sec = Column(Float, nullable=False)
    end_sec = Column(Float, nullable=False)
    clip_type = Column(String, default="highlight")  # "highlight" | "full_presence" | "event"

    created_at = Column(DateTime, default=datetime.utcnow)

    game = relationship("Game", back_populates="player_clips")
