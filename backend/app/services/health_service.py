"""Health verification service checking real SQLite and Ollama state."""

from datetime import datetime, timezone

from app.core.config import Settings
from app.database.sqlite import check_db_health
from app.models.health import DatabaseHealth, HealthResponse
from app.services.llm_service import probe_ollama


async def get_system_health(settings: Settings) -> HealthResponse:
    """Compute live system health from SQLite and Ollama probes."""
    db_info = check_db_health(settings.resolved_database_path)
    db_health = DatabaseHealth(**db_info)
    ollama_health = await probe_ollama(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL)

    overall_status = (
        "healthy"
        if ollama_health.status == "reachable" and ollama_health.model_available is True
        else "degraded"
    )
    return HealthResponse(
        status=overall_status,
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc).isoformat(),
        embedding_model=settings.EMBEDDING_MODEL,
        database=db_health,
        ollama=ollama_health,
    )
