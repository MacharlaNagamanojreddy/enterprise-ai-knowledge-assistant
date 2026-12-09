"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Enterprise AI Knowledge Assistant"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://kb_user:kb_password@localhost:5432/kb_assistant"

    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Role for self-registered accounts after the first (who becomes admin). Viewer is
    # least-privilege: read-only until an admin promotes them.
    default_signup_role: Literal["viewer", "member"] = "viewer"

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    upload_dir: str = "./storage/uploads"
    max_upload_size_mb: int = 20

    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    openai_api_key: str = ""
    # Any OpenAI-compatible endpoint (OpenRouter, Azure OpenAI, local servers). Empty = OpenAI.
    openai_base_url: str | None = None
    embedding_batch_size: int = Field(default=64, ge=1, le=2048)

    # Generation
    llm_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    llm_max_output_tokens: int = Field(default=800, ge=50, le=8000)
    # Upper bound on retrieved source text placed in the prompt.
    llm_context_max_tokens: int = Field(default=3500, ge=200, le=100_000)

    # Retrieval
    retrieval_top_k: int = Field(default=5, ge=1, le=50)
    # Cosine similarity floor; chunks below it are treated as irrelevant. Tune per model.
    retrieval_min_score: float = Field(default=0.30, ge=-1.0, le=1.0)
    # Hybrid search: exact keyword matches may sit this far below the semantic threshold.
    retrieval_keyword_slack: float = Field(default=0.15, ge=0.0, le=1.0)

    # Chunking (measured in tokens of the cl100k_base encoding)
    chunk_size_tokens: int = Field(default=500, ge=50, le=4000)
    chunk_overlap_tokens: int = Field(default=75, ge=0)

    @field_validator("chunk_overlap_tokens")
    @classmethod
    def overlap_smaller_than_chunk(cls, value: int, info) -> int:
        size = info.data.get("chunk_size_tokens", 500)
        if value >= size:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be smaller than CHUNK_SIZE_TOKENS")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [o.strip() for o in value.split(",") if o.strip()]
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_default_secret_in_production(cls, value: str, info) -> str:
        if info.data.get("environment") == "production" and value == "change-me":
            raise ValueError("JWT_SECRET_KEY must be set to a strong secret in production")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
