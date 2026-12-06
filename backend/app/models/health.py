"""Pydantic schemas for health check and API metadata responses."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Real-time SQLite database connectivity check."""

    status: Literal["connected", "error"]
    database_path: str
    latency_ms: Optional[float] = None
    schema_version: Optional[str] = None
    error: Optional[str] = None


class OllamaHealth(BaseModel):
    """Real-time Ollama service reachability check."""

    status: Literal["reachable", "unreachable"]
    base_url: str
    configured_model: str
    model_available: Optional[bool] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: Literal["healthy", "degraded", "unhealthy"]
    app_name: str
    version: str
    environment: str
    timestamp: str
    embedding_model: str = Field(description="Configured Sentence Transformers model name")
    database: DatabaseHealth
    ollama: OllamaHealth
