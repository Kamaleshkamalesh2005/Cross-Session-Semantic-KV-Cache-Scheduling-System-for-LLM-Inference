"""Health check endpoint router."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.health import HealthResponse
from app.services.health_service import get_system_health

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API, SQLite database, and Ollama connectivity",
)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return real-time connectivity status for the backend, SQLite, and Ollama."""
    return await get_system_health(settings)
