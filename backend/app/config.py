from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ResearchLab"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://localhost:5432/researchlab"

    # CORS: comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000"
    # Neon Auth (managed Better Auth). When AUTH_JWKS_URL is set, every user-scoped request needs a valid
    # `Authorization: Bearer <jwt>`; without it, development falls back to the X-User-Email header.
    auth_jwks_url: str | None = None
    auth_issuer: str | None = None

    # LLM (Claude). Optional: without it, query understanding falls back to a deterministic parser.
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"

    # Academic sources
    semantic_scholar_api_key: str | None = None
    openalex_mailto: str | None = None  # joins OpenAlex's polite pool
    crossref_mailto: str | None = None
    source_timeout_seconds: float = 20.0
    per_source_limit: int = 40

    # Embeddings / reranking
    embedding_provider: str = Field(default="fastembed", description="fastembed | voyage | none")
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_provider: str = Field(default="fastembed", description="fastembed | voyage | none")
    reranker_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    voyage_api_key: str | None = None
    voyage_embedding_model: str = "voyage-3.5-lite"
    voyage_rerank_model: str = "rerank-2.5-lite"
    model_cache_dir: str | None = None
    # Local ONNX inference batch size. 32 peaks at ~1.6 GB RSS; 8 at ~0.85 GB, which fits small serverless instances.
    inference_batch_size: int = 8

    # Auth (development: single local user identified by header or default)
    default_user_email: str = "researcher@local"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
