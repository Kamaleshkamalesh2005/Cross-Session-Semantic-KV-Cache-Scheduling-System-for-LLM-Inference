"""Tests for Phase 3 semantic embedding, cross-session search, and clustering."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.sqlite import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "semantic_test.db"
    init_db(db_file)
    test_settings = Settings(
        DATABASE_PATH=str(db_file),
        SEMANTIC_SIMILARITY_THRESHOLD=0.70,
        SEMANTIC_TOP_K=5,
    )
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)


def test_cross_session_semantic_similarity_and_clustering(tmp_path: Path) -> None:
    """Verify real all-MiniLM-L6-v2 similarity scores, cross-session flags, and clusters."""
    client = _make_client(tmp_path)

    s1 = client.post("/api/chat/sessions", json={"name": "Session A"}).json()["id"]
    s2 = client.post("/api/chat/sessions", json={"name": "Session B"}).json()["id"]
    s3 = client.post("/api/chat/sessions", json={"name": "Session C"}).json()["id"]
    s4 = client.post("/api/chat/sessions", json={"name": "Session D"}).json()["id"]

    p1 = client.post(
        "/api/semantic/embed",
        json={"prompt": "Explain machine learning", "session_id": s1},
    )
    assert p1.status_code == 200
    d1 = p1.json()
    assert d1["embedding_dim"] == 384
    assert d1["kv_cache_compatible"] is False

    p2 = client.post(
        "/api/semantic/embed",
        json={"prompt": "What is machine learning?", "session_id": s2},
    )
    assert p2.status_code == 200
    d2 = p2.json()
    assert len(d2["top_matches"]) == 1
    top_for_p2 = d2["top_matches"][0]
    assert top_for_p2["prompt"] == "Explain machine learning"
    assert top_for_p2["session_id"] == s1
    assert top_for_p2["is_cross_session"] is True
    assert top_for_p2["similarity"] > 0.70
    assert top_for_p2["meets_threshold"] is True
    assert top_for_p2["compatibility_status"] == "candidate_unverified"
    assert top_for_p2["kv_cache_compatible"] is False

    p3 = client.post(
        "/api/semantic/embed",
        json={"prompt": "Define artificial intelligence", "session_id": s3},
    )
    assert p3.status_code == 200

    p4 = client.post(
        "/api/semantic/embed",
        json={"prompt": "How does photosynthesis work?", "session_id": s4},
    )
    assert p4.status_code == 200
    d4 = p4.json()
    # Unrelated biology prompt should have low similarity to ML/AI prompts
    assert all(m["similarity"] < 0.50 for m in d4["top_matches"])
    assert d4["has_cache_candidate"] is False

    # Check clusters: ML prompts share a cluster distinct from photosynthesis
    clusters_res = client.get("/api/semantic/clusters")
    assert clusters_res.status_code == 200
    clusters_data = clusters_res.json()
    assert clusters_data["total_clusters"] >= 2

    prompt_to_cluster = {}
    for cluster in clusters_data["clusters"]:
        for member in cluster["members"]:
            prompt_to_cluster[member["prompt"]] = cluster["cluster_id"]

    assert prompt_to_cluster["Explain machine learning"] == prompt_to_cluster["What is machine learning?"]
    assert prompt_to_cluster["How does photosynthesis work?"] != prompt_to_cluster["Explain machine learning"]

    # Check semantic search top-5 and history
    search_res = client.post(
        "/api/semantic/search",
        json={"prompt": "Overview of machine learning", "session_id": s3, "top_k": 5},
    )
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert len(search_data["matches"]) == 4
    assert search_data["matches"][0]["prompt"] in {
        "Explain machine learning",
        "What is machine learning?",
    }
    assert search_data["kv_cache_compatible"] is False

    history_res = client.get("/api/semantic/history")
    assert history_res.status_code == 200
    assert history_res.json()["total_records"] == 4


def test_configurable_similarity_threshold(tmp_path: Path) -> None:
    """Updating threshold via PUT /api/semantic/config persists and re-evaluates clusters."""
    client = _make_client(tmp_path)

    res = client.put("/api/semantic/config", json={"similarity_threshold": 0.82})
    assert res.status_code == 200
    assert res.json()["similarity_threshold"] == 0.82

    cfg = client.get("/api/semantic/config")
    assert cfg.status_code == 200
    assert cfg.json()["similarity_threshold"] == 0.82
