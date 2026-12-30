"""
Storage abstraction: uses S3-compatible object storage when configured,
otherwise falls back to local disk under settings.local_storage_root so the
whole app runs with zero cloud setup for local development.
"""
import os
import shutil
import uuid

import boto3
from botocore.client import Config as BotoConfig

from app.config import settings


class StorageService:
    def __init__(self):
        self._use_s3 = bool(settings.s3_endpoint_url) or settings.environment == "production"
        if self._use_s3:
            self.client = boto3.client(
                "s3",
                endpoint_url=settings.s3_endpoint_url,
                aws_access_key_id=settings.s3_access_key,
                aws_secret_access_key=settings.s3_secret_key,
                config=BotoConfig(signature_version="s3v4"),
                region_name=settings.s3_region,
            )
        else:
            os.makedirs(settings.local_storage_root, exist_ok=True)

    def save_file(self, local_path: str, bucket: str, key: str | None = None) -> str:
        key = key or f"{uuid.uuid4()}_{os.path.basename(local_path)}"

        if self._use_s3:
            self.client.upload_file(local_path, bucket, key)
            if settings.s3_endpoint_url:
                return f"{settings.s3_endpoint_url}/{bucket}/{key}"
            return f"https://{bucket}.s3.{settings.s3_region}.amazonaws.com/{key}"
        else:
            dest_dir = os.path.join(settings.local_storage_root, bucket)
            os.makedirs(dest_dir, exist_ok=True)
            dest_path = os.path.join(dest_dir, key)
            shutil.copy(local_path, dest_path)
            return f"/static/{bucket}/{key}"

    def get_local_path_for_processing(self, url: str) -> str:
        """Given a stored URL, return a local filesystem path the CV pipeline can open
        with cv2.VideoCapture. Downloads from S3 to a temp file if needed."""
        if url.startswith("/static/"):
            relative = url[len("/static/"):]
            return os.path.join(settings.local_storage_root, relative)

        if self._use_s3:
            # Parse bucket/key out of the URL and download to a temp path.
            tmp_path = f"/tmp/{uuid.uuid4()}.mp4"
            # Expects urls of the form produced by save_file above.
            parts = url.split("/")
            bucket, key = parts[-2], parts[-1]
            self.client.download_file(bucket, key, tmp_path)
            return tmp_path

        raise ValueError(f"Cannot resolve local path for URL: {url}")


storage_service = StorageService()
