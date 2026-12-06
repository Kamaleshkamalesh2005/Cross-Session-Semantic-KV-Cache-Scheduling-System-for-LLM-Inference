"""Environment-backed application configuration."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=(
            str(PROJECT_ROOT / ".env"),
            str(BACKEND_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Cross-Session Semantic KV-Cache Scheduling System for LLM Inference"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    API_PREFIX: str = "/api"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    DATABASE_PATH: str = "./data/kv_cache_scheduler.db"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2:1b"
    OLLAMA_TIMEOUT_SECONDS: float = 120.0
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    SEMANTIC_SIMILARITY_THRESHOLD: float = 0.70
    SEMANTIC_TOP_K: int = 5
    CACHE_SCHEDULER_ALGORITHM: str = "PROPOSED"
    CACHE_GPU_CAPACITY_MB: float = 64.0
    CACHE_RAM_CAPACITY_MB: float = 256.0
    CACHE_SSD_CAPACITY_MB: float = 1024.0
    CACHE_COLD_STORAGE_DIR: str = "./data/kv_cache_cold"
    CACHE_MIN_PREFIX_TOKENS: int = 3
    LOG_LEVEL: str = Field(default="INFO")

    @property
    def resolved_cold_storage_dir(self) -> Path:
        """Resolve relative SSD cold cache storage path against backend directory."""
        cold_path = Path(self.CACHE_COLD_STORAGE_DIR)
        if cold_path.is_absolute():
            return cold_path
        return (BACKEND_DIR / cold_path).resolve()

    @property
    def cors_origins_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def resolved_database_path(self) -> Path:
        """Resolve relative database paths against the backend directory."""
        db_path = Path(self.DATABASE_PATH)
        if db_path.is_absolute():
            return db_path
        return (BACKEND_DIR / db_path).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
