"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "invoice-reader-python"
    environment: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000

    # Security
    secret_key: str = "change-me"
    api_key_header: str = "X-API-Key"

    # Database
    database_url: str = "postgresql+asyncpg://invoice:invoice@localhost:5432/invoice"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Rate limiting
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60

    # OpenAI Vision
    openai_api_key: str | None = None
    vision_model: str = "gpt-4o"
    vision_max_tokens: int = 4096

    # OCR
    tesseract_cmd: str = "tesseract"
    ocr_language: str = "eng"
    ocr_dpi: int = 300
    pdf_text_min_chars: int = 40

    # Storage
    storage_backend: str = "local"
    storage_dir: str = "./storage_data"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "invoices"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"

    # Uploads
    max_upload_bytes: int = 25 * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
