"""Backend API and SQLite health check tests."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.sqlite import init_db
from app.main import create_app
from app.models.health import OllamaHealth


def test_health_check_with_real_sqlite(tmp_path: Path) -> None:
    """GET /api/health returns live SQLite connectivity and respects CORS."""
    db_file = tmp_path / "test_kv_cache.db"
    init_db(db_file)

    test_settings = Settings(
        DATABASE_PATH=str(db_file),
        CORS_ORIGINS="http://localhost:5173",
    )
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings

    mocked_ollama = OllamaHealth(
        status="unreachable",
        base_url=test_settings.OLLAMA_BASE_URL,
        configured_model=test_settings.OLLAMA_MODEL,
        model_available=None,
        error="Connection refused in test environment",
    )

    with patch("app.services.health_service.probe_ollama", new=AsyncMock(return_value=mocked_ollama)):
        client = TestClient(app)
        response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"

    data = response.json()
    assert data["status"] == "degraded"
    assert data["app_name"] == "Cross-Session Semantic KV-Cache Scheduling System for LLM Inference"
    assert data["database"]["status"] == "connected"
    assert data["database"]["schema_version"] == "5"
    assert isinstance(data["database"]["latency_ms"], float)
    assert data["ollama"]["configured_model"] == "llama3.2:1b"


def test_health_check_database_error_returns_503(tmp_path: Path) -> None:
    """GET /api/health returns structured 503 error if SQLite fails."""
    invalid_db_path = tmp_path / "nonexistent_dir_blocked"
    invalid_db_path.write_text("not a directory", encoding="utf-8")

    test_settings = Settings(DATABASE_PATH=str(invalid_db_path / "db.sqlite"))
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings

    client = TestClient(app)
    response = client.get("/api/health")

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "database_unavailable"
