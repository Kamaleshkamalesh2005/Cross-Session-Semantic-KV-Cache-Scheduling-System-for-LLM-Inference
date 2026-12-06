"""Tests for chat sessions, isolated SQLite history, and Ollama service integration."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.database.sqlite import init_db
from app.main import create_app
from app.services.llm_service import LLMGenerationResult


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "chat_test.db"
    init_db(db_file)
    test_settings = Settings(DATABASE_PATH=str(db_file))
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)


def test_session_lifecycle_crud(tmp_path: Path) -> None:
    """Create, list, rename, and delete sessions persisted in SQLite."""
    client = _make_client(tmp_path)

    create_res = client.post("/api/chat/sessions", json={"name": "Session A"})
    assert create_res.status_code == 201
    session_a = create_res.json()
    assert session_a["name"] == "Session A"
    assert session_a["status"] == "active"

    list_res = client.get("/api/chat/sessions")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    rename_res = client.patch(
        f"/api/chat/sessions/{session_a['id']}",
        json={"name": "ML Research"},
    )
    assert rename_res.status_code == 200
    assert rename_res.json()["name"] == "ML Research"

    delete_res = client.delete(f"/api/chat/sessions/{session_a['id']}")
    assert delete_res.status_code == 204

    assert client.get("/api/chat/sessions").json() == []


def test_separate_session_histories_and_ollama_context(tmp_path: Path) -> None:
    """Verify conversation context is maintained separately per session in SQLite."""
    client = _make_client(tmp_path)

    s1 = client.post("/api/chat/sessions", json={"name": "Session A"}).json()
    s2 = client.post("/api/chat/sessions", json={"name": "Session B"}).json()

    captured_calls: list[list[dict[str, str]]] = []

    async def fake_ollama(_settings: Settings, messages: list[dict[str, str]]) -> LLMGenerationResult:
        captured_calls.append(messages)
        return LLMGenerationResult(
            content=f"Reply #{len(captured_calls)}",
            model="llama3.2:1b",
            latency_ms=125.5,
            prompt_tokens=12,
            completion_tokens=8,
            tokens_per_sec=40.0,
        )

    with patch("app.services.chat_service.generate_chat_completion", new=AsyncMock(side_effect=fake_ollama)):
        r1 = client.post("/api/chat", json={"session_id": s1["id"], "prompt": "Hello A1"})
        assert r1.status_code == 200
        r2 = client.post("/api/chat", json={"session_id": s2["id"], "prompt": "Hello B1"})
        assert r2.status_code == 200
        r3 = client.post("/api/chat", json={"session_id": s1["id"], "prompt": "Followup A2"})
        assert r3.status_code == 200

    # Session B should only see its own turn, while Session A's 2nd turn includes prior Session A context
    assert captured_calls[0] == [{"role": "user", "content": "Hello A1"}]
    assert captured_calls[1] == [{"role": "user", "content": "Hello B1"}]
    assert captured_calls[2] == [
        {"role": "user", "content": "Hello A1"},
        {"role": "assistant", "content": "Reply #1"},
        {"role": "user", "content": "Followup A2"},
    ]

    h1 = client.get(f"/api/chat/history/{s1['id']}").json()
    h2 = client.get(f"/api/chat/history/{s2['id']}").json()
    assert len(h1["messages"]) == 4
    assert len(h2["messages"]) == 2

    clear_res = client.delete(f"/api/chat/history/{s1['id']}")
    assert clear_res.status_code == 200
    assert clear_res.json()["deleted_messages"] == 4
    assert len(client.get(f"/api/chat/history/{s1['id']}").json()["messages"]) == 0


def test_chat_propagates_ollama_error_without_faking(tmp_path: Path) -> None:
    """When Ollama fails, return structured error and do not persist fake reply."""
    client = _make_client(tmp_path)
    s1 = client.post("/api/chat/sessions", json={"name": "Session A"}).json()

    err = ExternalServiceError(
        message="Cannot connect to Ollama",
        status_code=503,
        code="ollama_unreachable",
    )
    with patch("app.services.chat_service.generate_chat_completion", new=AsyncMock(side_effect=err)):
        res = client.post("/api/chat", json={"session_id": s1["id"], "prompt": "Test"})

    assert res.status_code == 503
    assert res.json()["error"]["code"] == "ollama_unreachable"
    assert client.get(f"/api/chat/history/{s1['id']}").json()["messages"] == []
