from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralizes runtime config so providers stay swappable by env only."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "RAG Knowledge Base API"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "change-me"

    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/kb_db"

    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    llm_provider: str = "aicredits"
    embedding_provider: str = "aicredits"
    aicredits_base_url: str = "https://api.aicredits.in/v1"
    aicredits_api_key: str = Field(default="sk-replace-me", repr=False)
    llm_model: str = "openai/gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    storage_provider: str = "mega"
    mega_email: str = ""
    mega_password: str = Field(default="", repr=False)
    mega_root_folder: str = "kb-documents"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

