import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db.session import Base, engine
from app.routers import players, games, live

# Import models so they register with Base.metadata before create_all runs.
from app.models import core  # noqa: F401

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(players.router)
app.include_router(games.router)
app.include_router(live.router)

# Serve locally-stored videos/clips/photos when not using S3.
os.makedirs(settings.local_storage_root, exist_ok=True)
app.mount("/static", StaticFiles(directory=settings.local_storage_root), name="static")


@app.on_event("startup")
def on_startup():
    # For local dev convenience. In production, use Alembic migrations
    # (backend/migrations) instead of create_all.
    if settings.environment == "development":
        Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}
