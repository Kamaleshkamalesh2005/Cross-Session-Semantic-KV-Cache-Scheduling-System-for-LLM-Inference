"""Unit and API tests for Phase 4 KV-cache scheduling algorithms, storage, and compatibility."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.cache_repository import insert_cache_entry
from app.database.sqlite import init_db
from app.main import create_app
from app.services.cache_compatibility import (
    build_incoming_context,
    validate_kv_compatibility,
)
from app.services.cache_scheduler import (
    assign_tiers_by_capacity,
    score_entries,
    select_eviction_victims,
)
from app.services.cache_storage import build_kv_descriptor
from app.services.llm_service import LLMGenerationResult


def _make_sample_entry(
    cache_id: str,
    last_accessed_at: str,
    access_frequency: int,
    recomputation_cost_ms: float,
    cache_size_bytes: int,
    popularity_trend: float,
) -> dict:
    return {
        "cache_id": cache_id,
        "session_id": None,
        "prompt_id": None,
        "prompt_preview": f"Prompt {cache_id}",
        "model_id": "llama3.2:1b",
        "model_revision": "ollama-llama3.2-1b-q4_k_m",
        "tokenizer_id": "llama3.2-deterministic-subword",
        "tokenizer_version": "1.0",
        "token_ids": [1, 2, 3, 4],
        "token_count": 4,
        "prefix_hash": f"hash-{cache_id}",
        "num_layers": 16,
        "num_kv_heads": 8,
        "head_dim": 64,
        "dtype": "fp16",
        "kv_layout": "BHND",
        "position_offset": 0,
        "attention_mode": "causal_sdpa",
        "system_prompt_hash": "abc123",
        "max_seq_len": 8192,
        "created_at": last_accessed_at,
        "last_accessed_at": last_accessed_at,
        "access_frequency": access_frequency,
        "recent_access_timestamps": [last_accessed_at],
        "popularity_trend": popularity_trend,
        "recomputation_cost_ms": recomputation_cost_ms,
        "cache_size_bytes": cache_size_bytes,
        "storage_tier": "GPU",
        "compatibility_status": "validated_simulated",
        "execution_mode": "simulated_kv_management",
        "last_utility_score": 0.0,
        "scheduling_reason": "",
        "cold_file_path": None,
    }


def test_lru_scheduler_ranking_and_eviction() -> None:
    """LRU ranks most recently accessed highest and evicts oldest entry first."""
    now = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    entries = [
        _make_sample_entry("old", (now - timedelta(minutes=30)).isoformat(), 10, 100.0, 1000, 0.9),
        _make_sample_entry("mid", (now - timedelta(minutes=5)).isoformat(), 2, 50.0, 1000, 0.3),
        _make_sample_entry("new", (now - timedelta(seconds=10)).isoformat(), 1, 20.0, 1000, 0.1),
    ]

    ranked = score_entries(entries, algorithm="LRU", now_ts=now.timestamp())
    assert [r.entry["cache_id"] for r in ranked] == ["new", "mid", "old"]

    victims = select_eviction_victims(entries, algorithm="LRU", count=1, now_ts=now.timestamp())
    assert victims[0].entry["cache_id"] == "old"


def test_lfu_scheduler_ranking_and_eviction() -> None:
    """LFU ranks highest access frequency first and evicts lowest frequency first."""
    now = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    entries = [
        _make_sample_entry("rare", now.isoformat(), 1, 500.0, 1000, 0.9),
        _make_sample_entry("frequent", (now - timedelta(minutes=20)).isoformat(), 15, 20.0, 1000, 0.2),
        _make_sample_entry("medium", (now - timedelta(minutes=1)).isoformat(), 5, 100.0, 1000, 0.5),
    ]

    ranked = score_entries(entries, algorithm="LFU", now_ts=now.timestamp())
    assert [r.entry["cache_id"] for r in ranked] == ["frequent", "medium", "rare"]

    victims = select_eviction_victims(entries, algorithm="LFU", count=1, now_ts=now.timestamp())
    assert victims[0].entry["cache_id"] == "rare"


def test_proposed_utility_scheduler_and_tier_placement() -> None:
    """Proposed scheduler normalizes all 5 factors and assigns GPU -> RAM -> SSD -> EVICTED."""
    now = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    entries = [
        # High frequency, very recent, high recomputation cost, strong trend, small size
        _make_sample_entry("high-util", (now - timedelta(seconds=5)).isoformat(), 12, 450.0, 1000, 0.95),
        # Moderate stats, medium size
        _make_sample_entry("mid-util", (now - timedelta(seconds=45)).isoformat(), 4, 200.0, 1000, 0.55),
        # Stale, low frequency, cheap recomputation, huge size penalty
        _make_sample_entry("low-util", (now - timedelta(minutes=25)).isoformat(), 1, 30.0, 2000, 0.05),
    ]

    ranked = score_entries(entries, algorithm="PROPOSED", now_ts=now.timestamp())
    assert [r.entry["cache_id"] for r in ranked] == ["high-util", "mid-util", "low-util"]
    assert ranked[0].utility_score > ranked[1].utility_score > ranked[2].utility_score

    # Place across tight tier capacities: GPU=1000, RAM=1000, SSD=1000 -> low-util (2000B) overflows to EVICTED
    capacities = {"GPU": 1000, "RAM": 1000, "SSD": 1000}
    placements = assign_tiers_by_capacity(
        entries,
        algorithm="PROPOSED",
        capacities=capacities,
        now_ts=now.timestamp(),
    )
    tier_map = {entry["cache_id"]: tier for entry, tier, _score, _reason in placements}
    assert tier_map == {
        "high-util": "GPU",
        "mid-util": "RAM",
        "low-util": "EVICTED",
    }


def test_kv_compatibility_rejects_semantic_without_exact_prefix(tmp_path: Path) -> None:
    """Semantically similar prompts without matching token prefixes must NOT pass KV reuse."""
    settings = Settings(DATABASE_PATH=str(tmp_path / "compat.db"))
    desc = build_kv_descriptor("Explain machine learning", settings)
    cached_entry = {
        "cache_id": "kv-1",
        "prompt_preview": "Explain machine learning",
        "model_id": desc.model_id,
        "model_revision": desc.model_revision,
        "tokenizer_id": desc.tokenizer_id,
        "tokenizer_version": desc.tokenizer_version,
        "token_ids": desc.token_ids,
        "num_layers": desc.num_layers,
        "num_kv_heads": desc.num_kv_heads,
        "head_dim": desc.head_dim,
        "dtype": desc.dtype,
        "kv_layout": desc.kv_layout,
        "position_offset": desc.position_offset,
        "attention_mode": desc.attention_mode,
        "system_prompt_hash": desc.system_prompt_hash,
        "max_seq_len": desc.max_seq_len,
        "storage_tier": "GPU",
    }

    # Semantically similar, but starts with "What" instead of "Explain" -> prefix=0 -> INCOMPATIBLE
    divergent_ctx = build_incoming_context("What is machine learning?", settings)
    divergent_res = validate_kv_compatibility(divergent_ctx, cached_entry, min_prefix_tokens=3)
    assert divergent_res.is_compatible is False
    assert divergent_res.matched_prefix_tokens == 0
    assert any("Exact token prefix" in r or "prefix" in r.lower() for r in divergent_res.rejection_reasons)

    # Exact leading prefix match -> COMPATIBLE (in simulated mode)
    prefix_ctx = build_incoming_context("Explain machine learning in simple terms", settings)
    prefix_res = validate_kv_compatibility(prefix_ctx, cached_entry, min_prefix_tokens=3)
    assert prefix_res.is_compatible is True
    assert prefix_res.matched_prefix_tokens == 3

    # Model revision mismatch -> INCOMPATIBLE
    bad_model_ctx = build_incoming_context(
        "Explain machine learning in simple terms",
        settings,
        overrides={"model_revision": "different-revision"},
    )
    assert validate_kv_compatibility(bad_model_ctx, cached_entry, min_prefix_tokens=3).is_compatible is False

    # Tokenizer mismatch -> INCOMPATIBLE
    bad_tok_ctx = build_incoming_context(
        "Explain machine learning in simple terms",
        settings,
        overrides={"tokenizer_id": "other-tokenizer"},
    )
    assert validate_kv_compatibility(bad_tok_ctx, cached_entry, min_prefix_tokens=3).is_compatible is False

    # KV tensor dimension mismatch -> INCOMPATIBLE
    bad_dim_ctx = build_incoming_context(
        "Explain machine learning in simple terms",
        settings,
        overrides={"num_layers": 32},
    )
    assert validate_kv_compatibility(bad_dim_ctx, cached_entry, min_prefix_tokens=3).is_compatible is False

    # Position offset mismatch -> INCOMPATIBLE
    bad_pos_ctx = build_incoming_context(
        "Explain machine learning in simple terms",
        settings,
        overrides={"position_offset": 12},
    )
    assert validate_kv_compatibility(bad_pos_ctx, cached_entry, min_prefix_tokens=3).is_compatible is False


def test_cache_api_endpoints_and_ssd_cold_storage(tmp_path: Path) -> None:
    """Verify /api/cache/* endpoints, SSD cold file creation/cleanup, and chat integration."""
    db_file = tmp_path / "cache_api.db"
    cold_dir = tmp_path / "cold_cache"
    init_db(db_file)
    test_settings = Settings(
        DATABASE_PATH=str(db_file),
        CACHE_COLD_STORAGE_DIR=str(cold_dir),
    )
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)

    fake_llm = LLMGenerationResult(
        content="Machine learning trains models from data.",
        model="llama3.2:1b",
        latency_ms=210.0,
        prompt_tokens=10,
        completion_tokens=12,
        tokens_per_sec=55.0,
    )

    with patch("app.services.chat_service.generate_chat_completion", new=AsyncMock(return_value=fake_llm)):
        s1 = client.post("/api/chat/sessions", json={"name": "Session A"}).json()["id"]
        c1 = client.post("/api/chat", json={"session_id": s1, "prompt": "Explain machine learning"})
        assert c1.status_code == 200
        decision1 = c1.json()["scheduling_decision"]
        assert decision1["execution_mode"] == "simulated_kv_management"
        assert decision1["selected_tier"] == "GPU"
        cache_id = decision1["cache_id"]

    # Overview & entries
    overview = client.get("/api/cache/overview")
    assert overview.status_code == 200
    ov_data = overview.json()
    assert ov_data["total_active_entries"] == 1
    assert ov_data["tiers"][0]["tier"] == "GPU"
    assert ov_data["tiers"][0]["tier_status"] == "Hot Cache · Active"
    assert ov_data["tiers"][0]["free_bytes"] > 0
    assert isinstance(ov_data["simulated_hit_rate_pct"], float)
    assert isinstance(ov_data["hardware_metrics_available"], bool)
    assert isinstance(ov_data["hardware_status_message"], str)

    entries = client.get("/api/cache/entries")
    assert entries.status_code == 200
    assert len(entries.json()) == 1

    # Migrate to SSD -> creates cold file on disk
    mig_ssd = client.post("/api/cache/migrate", json={"cache_id": cache_id, "target_tier": "SSD"})
    assert mig_ssd.status_code == 200
    ssd_entry = mig_ssd.json()["updated_entries"][0]
    assert ssd_entry["storage_tier"] == "SSD"
    cold_file = Path(ssd_entry["cold_file_path"])
    assert cold_file.exists()

    # Compatibility check endpoint
    compat = client.post(
        "/api/cache/compatibility-check",
        json={"cache_id": cache_id, "incoming_prompt": "What is machine learning?"},
    )
    assert compat.status_code == 200
    assert compat.json()["is_compatible"] is False

    # Switch scheduler algorithm via PUT /api/cache/scheduler
    sched = client.put("/api/cache/scheduler", json={"algorithm": "LFU", "rebalance_now": True})
    assert sched.status_code == 200
    assert sched.json()["algorithm"] == "LFU"

    # Evict entry -> removes SSD cold file
    evict = client.post("/api/cache/evict", json={"cache_id": cache_id})
    assert evict.status_code == 200
    assert cache_id in evict.json()["evicted_ids"]
    assert not cold_file.exists()
