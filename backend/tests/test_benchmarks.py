"""Unit and API tests for Phase 6 reproducible benchmarking and CSV export."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.sqlite import init_db
from app.main import create_app
from app.services.llm_service import LLMGenerationResult

ALL_SCENARIOS = [
    "repeated_identical",
    "semantically_similar",
    "unrelated_prompts",
    "varying_lengths",
    "constrained_capacities",
    "skewed_frequencies",
]


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "benchmarks_test.db"
    init_db(db_file)
    test_settings = Settings(DATABASE_PATH=str(db_file))
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)


def test_empty_benchmark_history_state(tmp_path: Path) -> None:
    """Fresh database returns 0 benchmark results rather than fabricated metrics."""
    client = _make_client(tmp_path)
    res = client.get("/api/benchmarks/results")
    assert res.status_code == 200
    assert res.json()["total_runs"] == 0
    assert res.json()["results"] == []


def test_all_six_scenarios_and_reproducibility(tmp_path: Path) -> None:
    """All 6 scenarios compare LRU, LFU, PROPOSED and reproduce identical metrics per seed."""
    client = _make_client(tmp_path)

    for scenario in ALL_SCENARIOS:
        res = client.post(
            "/api/benchmarks/run",
            json={
                "num_prompts": 8,
                "num_sessions": 3,
                "cache_capacity_mb": 1.0,
                "algorithm": "ALL",
                "scenario": scenario,
                "experiment_type": "simulated_scheduling",
                "seed": 42,
            },
        )
        assert res.status_code == 200
        batch = res.json()
        assert batch["experiment_type"] == "simulated_scheduling"
        assert batch["real_kv_reuse_executed"] is False
        assert [r["algorithm"] for r in batch["results"]] == ["LRU", "LFU", "PROPOSED"]

    # Reproducibility check with identical seed & config
    r1 = client.post(
        "/api/benchmarks/run",
        json={
            "num_prompts": 10,
            "num_sessions": 3,
            "cache_capacity_mb": 0.9,
            "algorithm": "PROPOSED",
            "scenario": "skewed_frequencies",
            "seed": 77,
        },
    ).json()["results"][0]
    r2 = client.post(
        "/api/benchmarks/run",
        json={
            "num_prompts": 10,
            "num_sessions": 3,
            "cache_capacity_mb": 0.9,
            "algorithm": "PROPOSED",
            "scenario": "skewed_frequencies",
            "seed": 77,
        },
    ).json()["results"][0]

    assert r1["cache_hit_rate_pct"] == r2["cache_hit_rate_pct"]
    assert r1["eviction_count"] == r2["eviction_count"]
    assert r1["recomputation_count"] == r2["recomputation_count"]
    assert r1["tier_distribution"] == r2["tier_distribution"]
    assert r1["config"]["seed"] == 77

    # Verify CSV export
    csv_res = client.get("/api/benchmarks/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    lines = csv_res.text.strip().splitlines()
    assert len(lines) == 21  # 1 header + 6*3 + 2 runs
    assert "algorithm,scenario,num_prompts" in lines[0]

    # Clear history
    del_res = client.delete("/api/benchmarks/results")
    assert del_res.status_code == 200
    assert del_res.json()["deleted_runs"] == 20
    assert client.get("/api/benchmarks/results").json()["total_runs"] == 0


def test_actual_inference_benchmark_mode_labels_honestly(tmp_path: Path) -> None:
    """Actual inference mode calls Ollama and honestly marks real_kv_reuse_executed=False."""
    client = _make_client(tmp_path)
    fake_llm = LLMGenerationResult(
        content="Simulated Ollama response.",
        model="llama3.2:1b",
        latency_ms=145.0,
        prompt_tokens=8,
        completion_tokens=6,
        tokens_per_sec=41.0,
    )

    with patch("app.services.benchmark_service.generate_chat_completion", new=AsyncMock(return_value=fake_llm)):
        res = client.post(
            "/api/benchmarks/run",
            json={
                "num_prompts": 4,
                "num_sessions": 2,
                "cache_capacity_mb": 1.2,
                "algorithm": "PROPOSED",
                "scenario": "repeated_identical",
                "experiment_type": "actual_inference",
                "seed": 42,
            },
        )
    assert res.status_code == 200
    body = res.json()
    assert body["experiment_type"] == "actual_inference"
    assert body["real_kv_reuse_executed"] is False
    assert body["results"][0]["avg_inference_latency_ms"] == 145.0
