"""
Backcourt backend configuration.

All values are overridable via environment variables (or a .env file in
the backend/ directory). Sensible local-dev defaults are provided so the
service boots without any extra setup.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General ---
    app_name: str = "Backcourt API"
    environment: str = "development"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # --- Database ---
    database_url: str = "postgresql+psycopg2://backcourt:backcourt@localhost:5432/backcourt"

    # --- Object storage (S3-compatible: AWS S3, MinIO, R2, etc.) ---
    s3_endpoint_url: str | None = None  # set for MinIO/R2; leave None for real AWS S3
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket_videos: str = "backcourt-videos"
    s3_bucket_clips: str = "backcourt-clips"
    s3_region: str = "us-east-1"

    # --- Local storage fallback (used if S3 isn't configured) ---
    local_storage_root: str = "./storage"

    # --- CV pipeline ---
    yolo_model_path: str = "yolov8n.pt"  # general object model (person + sports ball classes)
    ball_confidence_threshold: float = 0.35
    person_confidence_threshold: float = 0.45
    tracking_max_age_frames: int = 30  # frames a lost track is kept alive for re-matching
    frame_sample_rate: int = 2  # process every Nth frame for speed (raise for weaker hardware)

    # --- CORS ---
    cors_origins: list[str] = ["*"]


settings = Settings()
