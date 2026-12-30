import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.core import Player, Team
from app.models.schemas import PlayerCreate, PlayerOut, TeamCreate, TeamOut
from app.services.storage import storage_service

router = APIRouter(prefix="/api", tags=["players"])


@router.post("/teams", response_model=TeamOut)
def create_team(payload: TeamCreate, db: Session = Depends(get_db)):
    team = Team(name=payload.name)
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.get("/teams", response_model=list[TeamOut])
def list_teams(db: Session = Depends(get_db)):
    return db.query(Team).all()


@router.post("/players", response_model=PlayerOut)
def create_player(payload: PlayerCreate, db: Session = Depends(get_db)):
    if payload.team_id:
        team = db.query(Team).filter(Team.id == payload.team_id).first()
        if not team:
            raise HTTPException(404, "Team not found")

    player = Player(
        full_name=payload.full_name,
        jersey_number=payload.jersey_number,
        team_id=payload.team_id,
        position=payload.position,
        height_cm=payload.height_cm,
    )
    db.add(player)
    db.commit()
    db.refresh(player)
    return player


@router.get("/players", response_model=list[PlayerOut])
def list_players(team_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Player)
    if team_id:
        query = query.filter(Player.team_id == team_id)
    return query.all()


@router.get("/players/{player_id}", response_model=PlayerOut)
def get_player(player_id: str, db: Session = Depends(get_db)):
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(404, "Player not found")
    return player


@router.post("/players/{player_id}/photo", response_model=PlayerOut)
def upload_reference_photo(player_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload a reference photo used for player re-identification. Note: at
    typical game-camera distance, jersey-number OCR (see app/cv/identity.py)
    is the primary re-ID signal — this photo is stored for the human-facing
    roster UI and as a seed for future appearance-embedding matching.
    """
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(404, "Player not found")

    tmp_path = f"/tmp/{uuid.uuid4()}_{file.filename}"
    with open(tmp_path, "wb") as f:
        f.write(file.file.read())

    url = storage_service.save_file(tmp_path, bucket="backcourt-photos")
    os.remove(tmp_path)

    player.reference_photo_url = url
    db.commit()
    db.refresh(player)
    return player


@router.delete("/players/{player_id}")
def delete_player(player_id: str, db: Session = Depends(get_db)):
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(404, "Player not found")
    db.delete(player)
    db.commit()
    return {"ok": True}
