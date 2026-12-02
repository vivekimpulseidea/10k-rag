from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables and `.env`.

    Field names map to upper-case env vars (e.g. `chroma_dir` <- CHROMA_DIR).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: SecretStr | None = None  # falls back to OPENAI_API_KEY in the environment
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    chroma_dir: str = "./chroma_db"
    retrieval_k: int = 5
    chunk_size: int = 1200
    chunk_overlap: int = 150
    max_upload_mb: int = 50
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
