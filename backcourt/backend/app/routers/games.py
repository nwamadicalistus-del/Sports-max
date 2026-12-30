import os
import uuid
import json

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.core import Game, GameParticipant, Player, StatEvent, FlaggedEvent, PlayerClip
from app.models.schemas import (
    GameCreate, GameOut, StatEventOut, FlaggedEventOut, FlaggedEventReview, PlayerClipOut,
)
from app.services.storage import storage_service
from app.services.clipper import cut_and_concat
from app.cv.pipeline import process_video, merge_close_intervals

router = APIRouter(prefix="/api/games", tags=["games"])


@router.post("", response_model=GameOut)
def create_game(payload: GameCreate, db: Session = Depends(get_db)):
    game = Game(title=payload.title, venue=payload.venue, status="scheduled")
    db.add(game)
    db.flush()

    for pid in payload.player_ids:
        player = db.query(Player).filter(Player.id == pid).first()
        if not player:
            raise HTTPException(404, f"Player {pid} not found")
        db.add(GameParticipant(game_id=game.id, player_id=pid))

    db.commit()
    db.refresh(game)
    return game


@router.get("", response_model=list[GameOut])
def list_games(db: Session = Depends(get_db)):
    return db.query(Game).order_by(Game.scheduled_at.desc()).all()


@router.get("/{game_id}", response_model=GameOut)
def get_game(game_id: str, db: Session = Depends(get_db)):
    game = db.query(Game).filter(Game.id == game_id).first()
    if not game:
        raise HTTPException(404, "Game not found")
    return game


@router.post("/{game_id}/upload", response_model=GameOut)
def upload_game_video(
    game_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload a recorded game video (from live recording in the app, or an
    existing file). Stores it, then kicks off CV processing as a background
    task — poll GET /api/games/{id} for status, which flips
    scheduled -> processing -> completed.
    """
    game = db.query(Game).filter(Game.id == game_id).first()
    if not game:
        raise HTTPException(404, "Game not found")

    tmp_path = f"/tmp/{uuid.uuid4()}_{file.filename}"
    with open(tmp_path, "wb") as f:
        f.write(file.file.read())

    url = storage_service.save_file(tmp_path, bucket="backcourt-videos")
    game.raw_video_url = url
    game.status = "processing"
    db.commit()
    db.refresh(game)

    background_tasks.add_task(_process_game_video, game_id, tmp_path)

    return game


def _process_game_video(game_id: str, local_video_path: str):
    """
    Background job: runs the full CV pipeline over the uploaded video, then
    persists stat events, flagged events, and generates per-player clips.

    Runs in a fresh DB session since it executes outside the request's
    dependency-injected session.
    """
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        game = db.query(Game).filter(Game.id == game_id).first()
        if not game:
            return

        hoop_regions = json.loads(game.court_calibration) if game.court_calibration else None
        result = process_video(local_video_path, hoop_regions=hoop_regions)

        game.raw_video_duration_sec = result.duration_sec

        # Map resolved jersey numbers -> registered players in this game's roster.
        participants = db.query(GameParticipant).filter(GameParticipant.game_id == game_id).all()
        jersey_to_player = {}
        for gp in participants:
            player = db.query(Player).filter(Player.id == gp.player_id).first()
            if player:
                jersey_to_player[player.jersey_number] = (player, gp)

        tracker_id_to_player_id: dict[int, str] = {}
        for tracker_id, jersey_num in result.resolved_jerseys.items():
            match = jersey_to_player.get(jersey_num)
            if match:
                player, gp = match
                gp.tracker_id = tracker_id
                gp.identity_confirmed = True
                tracker_id_to_player_id[tracker_id] = player.id

        # Persist stat events (auto-suggested — still reviewable in the UI).
        for stat in result.stats:
            db.add(StatEvent(
                game_id=game_id,
                player_id=tracker_id_to_player_id.get(stat.tracker_id),
                event_type=stat.event_type,
                value=stat.value,
                timestamp_sec=stat.timestamp_sec,
                confidence=stat.confidence,
            ))

        # Persist flagged events (traveling/fouls — always human-reviewed).
        for flag in result.flags:
            db.add(FlaggedEvent(
                game_id=game_id,
                player_id=tracker_id_to_player_id.get(flag.tracker_id),
                event_type=flag.event_type,
                timestamp_sec=flag.timestamp_sec,
                confidence=flag.confidence,
                reason=flag.reason,
            ))

        db.commit()

        # Generate per-player clips from presence intervals.
        for tracker_id, intervals in result.presence_intervals.items():
            player_id = tracker_id_to_player_id.get(tracker_id)
            if not player_id:
                continue
            merged = merge_close_intervals(intervals)
            if not merged:
                continue
            try:
                clip_path = cut_and_concat(local_video_path, merged)
                clip_url = storage_service.save_file(clip_path, bucket="backcourt-clips")
                total_start = merged[0][0]
                total_end = merged[-1][1]
                db.add(PlayerClip(
                    game_id=game_id,
                    player_id=player_id,
                    clip_url=clip_url,
                    start_sec=total_start,
                    end_sec=total_end,
                    clip_type="full_presence",
                ))
                os.remove(clip_path)
            except Exception as e:
                # Clip generation failure shouldn't take down the whole job —
                # stats/flags are already saved above.
                print(f"Clip generation failed for tracker_id={tracker_id}: {e}")

        game.status = "completed"
        db.commit()

    finally:
        db.close()
        if os.path.exists(local_video_path):
            os.remove(local_video_path)


@router.get("/{game_id}/stats", response_model=list[StatEventOut])
def get_game_stats(game_id: str, db: Session = Depends(get_db)):
    return db.query(StatEvent).filter(StatEvent.game_id == game_id).order_by(StatEvent.timestamp_sec).all()


@router.get("/{game_id}/flags", response_model=list[FlaggedEventOut])
def get_game_flags(game_id: str, status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(FlaggedEvent).filter(FlaggedEvent.game_id == game_id)
    if status:
        query = query.filter(FlaggedEvent.review_status == status)
    return query.order_by(FlaggedEvent.timestamp_sec).all()


@router.patch("/{game_id}/flags/{flag_id}", response_model=FlaggedEventOut)
def review_flag(game_id: str, flag_id: str, payload: FlaggedEventReview, db: Session = Depends(get_db)):
    """Human review action: confirm or reject a candidate traveling/foul flag."""
    flag = db.query(FlaggedEvent).filter(FlaggedEvent.id == flag_id, FlaggedEvent.game_id == game_id).first()
    if not flag:
        raise HTTPException(404, "Flagged event not found")

    from datetime import datetime
    flag.review_status = payload.review_status
    flag.reviewed_by = payload.reviewed_by
    flag.reviewed_at = datetime.utcnow()
    db.commit()
    db.refresh(flag)
    return flag


@router.get("/{game_id}/clips", response_model=list[PlayerClipOut])
def get_game_clips(game_id: str, player_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(PlayerClip).filter(PlayerClip.game_id == game_id)
    if player_id:
        query = query.filter(PlayerClip.player_id == player_id)
    return query.all()
