import getpass
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[4]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Centralizes runtime config so providers stay swappable by env only."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "RAG Knowledge Base API"
    api_prefix: str = "/api"
    secret_key: str = "change-me"
    cors_origins: str = "http://127.0.0.1:3000,http://localhost:3000"
    redis_url: str = "redis://127.0.0.1:6379/0"
    ingestion_queue_name: str = "ingestion"

    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/kb_db"

    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "saga_refresh"

    llm_provider: str = "aicredits"
    embedding_provider: str = "aicredits"
    aicredits_base_url: str = "https://api.aicredits.in/v1"
    aicredits_api_key: str = Field(default="sk-replace-me", repr=False)
    llm_model: str = "openai/gpt-4o-mini"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536

    storage_provider: str = "s3"
    s3_endpoint_url: str = "https://s3.filebase.io"
    s3_bucket: str = ""
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = Field(default="", repr=False)
    s3_force_path_style: bool = True
    max_upload_bytes: int = 25 * 1024 * 1024
    ingestion_stale_after_minutes: int = 30
    mega_email: str = ""
    mega_password: str = Field(default="", repr=False)
    mega_root_folder: str = "kb-documents"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def normalize_local_dev_database_url(self) -> "Settings":
        """Make the checked-in placeholder work for local pnpm DB commands."""
        placeholder = "postgresql+asyncpg://user:password@localhost:5432/kb_db"
        if self.database_url == placeholder:
            self.database_url = f"postgresql+asyncpg://{getpass.getuser()}@localhost:5432/kb_db"
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
