from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CampusFlow"
    APP_ENV: str = "development"
    SECRET_KEY: str = "campusflow-dev-secret-key-change-in-production-7c4e1b9a8f2d"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'campusflow.db').as_posix()}"

    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_PATH: str = str(BACKEND_DIR / "storage" / "private_uploads")
    MAX_UPLOAD_SIZE_MB: int = 10
    S3_ENDPOINT_URL: str = ""
    S3_BUCKET_NAME: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_REGION: str = "us-east-1"

    EMAIL_BACKEND: str = "dev_log"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@alderwood.edu"
    SMTP_USE_TLS: bool = True

    SEED_DEMO_DATA: bool = True
    DEMO_INSTITUTION_NAME: str = "Alderwood University"
    DEMO_INSTITUTION_DOMAIN: str = "alderwood.edu"

    RATE_LIMIT_AUTH_PER_MINUTE: int = 30
    RATE_LIMIT_GENERAL_PER_MINUTE: int = 240

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    if settings.STORAGE_BACKEND == "local":
        os.makedirs(settings.LOCAL_STORAGE_PATH, exist_ok=True)
    return settings
