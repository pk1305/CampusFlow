from __future__ import annotations

import hashlib
import os
import re
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, status

from app.core.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
}

# Magic byte signatures for strict file content validation
MAGIC_SIGNATURES = {
    "pdf": [b"%PDF-"],
    "jpg": [b"\xff\xd8\xff"],
    "jpeg": [b"\xff\xd8\xff"],
    "png": [b"\x89PNG\r\n\x1a\n"],
}


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "document")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned[:160] or "document"


def validate_upload_content(
    filename: str, content_type: str, data: bytes, max_size_mb: int = 10
) -> Tuple[str, str, str]:
    """Validate file extension, MIME type, size, and magic bytes.

    Returns (safe_filename, extension, sha256_checksum).
    """
    safe_name = sanitize_filename(filename)
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload a PDF, JPG, or PNG file.",
        )

    if len(data) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file appears to be empty.",
        )

    max_bytes = min(max_size_mb, settings.MAX_UPLOAD_SIZE_MB) * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File size exceeds the {min(max_size_mb, settings.MAX_UPLOAD_SIZE_MB)} MB limit.",
        )

    signatures = MAGIC_SIGNATURES.get(ext, [])
    if signatures and not any(data.startswith(sig) for sig in signatures):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File contents do not match the declared file type. Please upload a valid PDF, JPG, or PNG.",
        )

    checksum = hashlib.sha256(data).hexdigest()
    normalized_mime = {
        "pdf": "application/pdf",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
    }.get(ext, content_type or "application/octet-stream")
    return safe_name, normalized_mime, checksum


class StorageBackend(ABC):
    name: str

    @abstractmethod
    def save(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        raise NotImplementedError

    @abstractmethod
    def load(self, key: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> None:
        raise NotImplementedError


class LocalPrivateStorage(StorageBackend):
    """Protected local storage adapter for development (never mounted publicly)."""

    name = "local"

    def __init__(self, root_dir: str):
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, key: str) -> Path:
        clean_key = key.replace("\\", "/").lstrip("/")
        if ".." in clean_key.split("/"):
            raise HTTPException(status_code=400, detail="Invalid storage path.")
        target = (self.root / clean_key).resolve()
        if self.root not in target.parents and target != self.root:
            raise HTTPException(status_code=400, detail="Invalid storage path.")
        return target

    def save(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        target = self._resolve_safe(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def load(self, key: str) -> bytes:
        target = self._resolve_safe(key)
        if not target.exists():
            raise HTTPException(status_code=404, detail="The requested file could not be found.")
        return target.read_bytes()

    def delete(self, key: str) -> None:
        target = self._resolve_safe(key)
        if target.exists():
            target.unlink()


class S3StorageBackend(StorageBackend):
    """S3-compatible private object storage adapter for production deployments."""

    name = "s3"

    def __init__(self):
        import boto3  # type: ignore

        if not settings.S3_BUCKET_NAME:
            raise RuntimeError("S3_BUCKET_NAME must be configured when STORAGE_BACKEND=s3")
        kwargs = {"region_name": settings.S3_REGION}
        if settings.S3_ENDPOINT_URL:
            kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL
        if settings.S3_ACCESS_KEY_ID and settings.S3_SECRET_ACCESS_KEY:
            kwargs["aws_access_key_id"] = settings.S3_ACCESS_KEY_ID
            kwargs["aws_secret_access_key"] = settings.S3_SECRET_ACCESS_KEY
        self.client = boto3.client("s3", **kwargs)
        self.bucket = settings.S3_BUCKET_NAME

    def save(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return key

    def load(self, key: str) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=key)
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)


def get_storage() -> StorageBackend:
    if settings.STORAGE_BACKEND.lower() == "s3":
        return S3StorageBackend()
    return LocalPrivateStorage(settings.LOCAL_STORAGE_PATH)


def generate_storage_key(prefix: str, extension: str) -> str:
    safe_ext = extension.lstrip(".").lower() or "bin"
    return f"{prefix}/{uuid.uuid4().hex}.{safe_ext}"
