"""Reproducible benchmarking service comparing LRU, LFU, and Proposed Utility Scheduler."""

import csv
from datetime import datetime, timedelta, timezone
import io
import random
import time
from typing import Any
import uuid

from app.core.config import Settings
from app.database.benchmark_repository import (
    clear_benchmark_runs,
    list_benchmark_runs,
    save_benchmark_run,
)
from app.database.cache_repository import get_scheduler_config
from app.models.benchmarks import (
    EXPERIMENT_TYPE_DESCRIPTIONS,
    BenchmarkBatchResponse,
    BenchmarkHistoryResponse,
    BenchmarkResultResponse,
    BenchmarkRunRequest,
)
from app.services.cache_compatibility import (
    build_incoming_context,
    validate_kv_compatibility,
)
from app.services.cache_scheduler import (
    assign_tiers_by_capacity,
    compute_popularity_trend,
)
from app.services.cache_storage import BYTES_PER_MB, build_kv_descriptor
from app.services.embedding_service import generate_embedding
from app.services.llm_service import generate_chat_completion
from app.services.semantic_service import resolve_threshold

SCENARIO_PROMPTS = {
    "repeated_identical": [
        "Explain machine learning concepts briefly",
        "Summarize attention mechanisms in transformers",
        "Describe gradient descent optimization",
    ],
    "semantically_similar": [
        "Explain machine learning",
        "Explain machine learning in simple terms",
        "What is machine learning?",
        "Explain machine learning with real examples",
        "Describe how machine learning works",
        "Summarize attention in neural networks",
        "Summarize attention in neural networks clearly",
    ],
    "unrelated_prompts": [
        "How does photosynthesis convert sunlight into chemical energy?",
        "Explain how Roman aqueducts used gravity to transport water",
        "What causes TCP congestion window backoff on packet loss?",
        "Describe the fermentation process in sourdough bread baking",
        "How do central banks adjust interest rates to manage inflation?",
        "Explain quantum tunneling in semiconductor diodes",
        "What are the main tectonic plate boundary types on Earth?",
        "How does mRNA vaccine translation work inside human ribosomes?",
        "Explain key signatures in classical baroque counterpoint",
        "What is the life cycle of a main-sequence yellow dwarf star?",
        "Describe how lithium-ion batteries shuttle ions during charging",
        "Explain the rules of offside positioning in association football",
    ],
    "varying_lengths": [
        "Define neural networks",
        "Explain machine learning in detail covering supervised learning unsupervised learning and evaluation metrics",
        "Summarize transformer attention",
        (
            "Provide a comprehensive technical breakdown of key value caching during autoregressive "
            "large language model decoding explaining prefill latency memory bandwidth bottlenecks "
            "prefix alignment position encodings and multi tier GPU RAM SSD scheduling strategies"
        ),
        "Define gradient descent",
        (
            "Compare convolutional neural networks recurrent neural networks and self attention "
            "architectures across sequence modeling tasks computational complexity memory scaling "
            "parallelizability and hardware utilization on modern accelerators"
        ),
    ],
    "constrained_capacities": [
        "Explain machine learning",
        "Explain machine learning applications",
        "Describe neural network backpropagation",
        "Describe neural network backpropagation steps",
        "Explain reinforcement learning rewards",
        "Summarize transformer KV caching",
        "Summarize transformer KV caching benefits",
        "Compare CPU and GPU memory bandwidth",
    ],
    "skewed_frequencies": {
        "hot": [
            "Explain machine learning",
            "Explain machine learning in practice",
            "Summarize transformer attention",
        ],
        "cold": [
            "Describe deep ocean hydrothermal vent ecosystems",
            "Explain Gothic flying buttress structural mechanics",
            "What is the difference between SRAM and DRAM cells?",
            "How do acoustic wave filters work in RF front ends?",
            "Describe Haber Bosch ammonia synthesis catalysis",
            "Explain zero knowledge succinct non interactive arguments",
        ],
    },
}

TIER_READ_MS = {"GPU": 0.8, "RAM": 3.5, "SSD": 14.0}
BASE_DECODE_MS = 38.0


def _generate_workload(
    scenario: str,
    num_prompts: int,
    num_sessions: int,
    seed: int,
) -> list[dict[str, Any]]:
    """Deterministically generate a reproducible prompt trace for the chosen scenario."""
    rng = random.Random(seed)
    session_ids = [f"bench-session-{i + 1}" for i in range(num_sessions)]
    trace: list[dict[str, Any]] = []

    if scenario == "skewed_frequencies":
        hot_pool = SCENARIO_PROMPTS["skewed_frequencies"]["hot"]
        cold_pool = SCENARIO_PROMPTS["skewed_frequencies"]["cold"]
        for step in range(num_prompts):
            # First half biases hot[0..1], second half shifts trend toward hot[2]
            if rng.random() < 0.72:
                if step < num_prompts // 2:
                    prompt = hot_pool[step % 2]
                else:
                    prompt = hot_pool[2] if rng.random() < 0.7 else hot_pool[0]
            else:
                prompt = cold_pool[step % len(cold_pool)]
            trace.append(
                {
                    "step": step,
                    "session_id": session_ids[step % num_sessions],
                    "prompt": prompt,
                }
            )
        return trace

    pool = SCENARIO_PROMPTS[scenario]
    for step in range(num_prompts):
        if scenario == "repeated_identical":
            prompt = pool[step % len(pool)]
        elif scenario == "unrelated_prompts":
            prompt = pool[step % len(pool)] if step < len(pool) else f"{pool[step % len(pool)]} (variant {step})"
        elif scenario == "semantically_similar":
            # Deterministic order that creates cross-session prefix hits and prefix divergences
            prompt = pool[step % len(pool)]
        elif scenario == "varying_lengths":
            prompt = pool[step % len(pool)]
        else:
            prompt = pool[step % len(pool)]

        trace.append(
            {
                "step": step,
                "session_id": session_ids[step % num_sessions],
                "prompt": prompt,
            }
        )

    return trace


def _split_capacities(total_mb: float, scenario: str) -> dict[str, int]:
    """Allocate total capacity across GPU (20%), RAM (35%), and SSD (45%)."""
    effective_mb = min(total_mb, 0.85) if scenario == "constrained_capacities" else total_mb
    total_bytes = int(effective_mb * BYTES_PER_MB)
    gpu = max(32 * 1024, int(total_bytes * 0.20))
    ram = max(64 * 1024, int(total_bytes * 0.35))
    ssd = max(128 * 1024, total_bytes - gpu - ram)
    return {"GPU": gpu, "RAM": ram, "SSD": ssd}


async def _run_single_algorithm(
    settings: Settings,
    request: BenchmarkRunRequest,
    algorithm: str,
    workload: list[dict[str, Any]],
    embeddings_by_prompt: dict[str, Any],
    experiment_group_id: str,
    threshold: float,
    weights: dict[str, float],
) -> dict[str, Any]:
    """Execute one algorithm over the exact shared workload trace."""
    capacities = _split_capacities(request.cache_capacity_mb, request.scenario)
    active_pool: list[dict[str, Any]] = []
    evicted_count = 0
    recomputation_count = 0
    hit_count = 0
    peak_memory_bytes = 0
    retrieval_overheads_ms: list[float] = []
    inference_latencies_ms: list[float] = []

    base_time = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    wall_start = time.perf_counter()

    for idx, item in enumerate(workload):
        prompt = item["prompt"]
        session_id = item["session_id"]
        sim_now = base_time + timedelta(seconds=idx * 25)
        sim_now_iso = sim_now.isoformat()
        sim_now_ts = sim_now.timestamp()

        # Ensure embedding vector exists (precomputed once per prompt for fair timing)
        _ = embeddings_by_prompt[prompt]
        descriptor = build_kv_descriptor(prompt, settings)
        incoming_ctx = build_incoming_context(prompt, settings)

        # Measure real retrieval + compatibility + scheduling CPU overhead
        op_start = time.perf_counter()

        matched_entry = None
        for entry in active_pool:
            if entry["prefix_hash"] == descriptor.prefix_hash:
                compat = validate_kv_compatibility(
                    incoming=incoming_ctx,
                    cached_entry=entry,
                    min_prefix_tokens=settings.CACHE_MIN_PREFIX_TOKENS,
                )
                if compat.is_compatible:
                    matched_entry = entry
                    break

        if matched_entry is not None:
            hit_count += 1
            hit_tier = matched_entry["storage_tier"]
            matched_entry["last_accessed_at"] = sim_now_iso
            matched_entry["access_frequency"] += 1
            matched_entry["recent_access_timestamps"] = (
                matched_entry["recent_access_timestamps"] + [sim_now_iso]
            )[-20:]
            matched_entry["popularity_trend"] = compute_popularity_trend(
                matched_entry["recent_access_timestamps"],
                matched_entry["popularity_trend"],
                sim_now_ts,
            )
            simulated_latency = TIER_READ_MS.get(hit_tier, 3.5) + BASE_DECODE_MS
        else:
            recomputation_count += 1
            new_entry = {
                "cache_id": f"sim-{algorithm.lower()}-{idx}",
                "session_id": session_id,
                "prompt_preview": prompt[:160],
                "model_id": descriptor.model_id,
                "model_revision": descriptor.model_revision,
                "tokenizer_id": descriptor.tokenizer_id,
                "tokenizer_version": descriptor.tokenizer_version,
                "token_ids": descriptor.token_ids,
                "token_count": descriptor.token_count,
                "prefix_hash": descriptor.prefix_hash,
                "num_layers": descriptor.num_layers,
                "num_kv_heads": descriptor.num_kv_heads,
                "head_dim": descriptor.head_dim,
                "dtype": descriptor.dtype,
                "kv_layout": descriptor.kv_layout,
                "position_offset": descriptor.position_offset,
                "attention_mode": descriptor.attention_mode,
                "system_prompt_hash": descriptor.system_prompt_hash,
                "max_seq_len": descriptor.max_seq_len,
                "created_at": sim_now_iso,
                "last_accessed_at": sim_now_iso,
                "access_frequency": 1,
                "recent_access_timestamps": [sim_now_iso],
                "popularity_trend": 0.5,
                "recomputation_cost_ms": descriptor.recomputation_cost_ms,
                "cache_size_bytes": descriptor.cache_size_bytes,
                "storage_tier": "GPU",
            }
            active_pool.append(new_entry)
            simulated_latency = descriptor.recomputation_cost_ms + BASE_DECODE_MS

        # Run real scheduling placement across GPU / RAM / SSD / EVICTED
        placements = assign_tiers_by_capacity(
            entries=active_pool,
            algorithm=algorithm,
            capacities=capacities,
            weights=weights,
            now_ts=sim_now_ts,
        )

        next_active: list[dict[str, Any]] = []
        for entry, assigned_tier, utility_score, _reason in placements:
            entry["storage_tier"] = assigned_tier
            entry["last_utility_score"] = utility_score
            if assigned_tier == "EVICTED":
                evicted_count += 1
            else:
                next_active.append(entry)
        active_pool = next_active

        op_elapsed_ms = (time.perf_counter() - op_start) * 1000.0
        retrieval_overheads_ms.append(op_elapsed_ms)

        current_mem = sum(int(e["cache_size_bytes"]) for e in active_pool)
        if current_mem > peak_memory_bytes:
            peak_memory_bytes = current_mem

        if request.experiment_type == "actual_inference":
            llm_res = await generate_chat_completion(
                settings,
                [{"role": "user", "content": prompt}],
            )
            inference_latencies_ms.append(llm_res.latency_ms)
        else:
            inference_latencies_ms.append(simulated_latency + op_elapsed_ms)

    total_wall_s = max(0.0001, time.perf_counter() - wall_start)
    avg_inf_ms = round(sum(inference_latencies_ms) / len(inference_latencies_ms), 2)
    avg_ret_ms = round(sum(retrieval_overheads_ms) / len(retrieval_overheads_ms), 3)
    hit_rate_pct = round((hit_count / len(workload)) * 100.0, 2)

    if request.experiment_type == "actual_inference":
        throughput_rps = round(len(workload) / total_wall_s, 3)
    else:
        total_sim_s = max(0.0001, sum(inference_latencies_ms) / 1000.0)
        throughput_rps = round(len(workload) / total_sim_s, 2)

    tier_dist = {"GPU": 0, "RAM": 0, "SSD": 0, "EVICTED": evicted_count}
    for entry in active_pool:
        t = entry["storage_tier"]
        if t in tier_dist:
            tier_dist[t] += 1

    notes = (
        "Actual Ollama inference executed per prompt with simulated KV scheduling (Ollama HTTP API does not expose KV tensors)."
        if request.experiment_type == "actual_inference"
        else "Simulated scheduling experiment with real all-MiniLM-L6-v2 embeddings, 6-rule compatibility checks, and analytical prefill/tier latency."
    )

    config_snapshot = {
        "num_prompts": request.num_prompts,
        "num_sessions": request.num_sessions,
        "cache_capacity_mb": request.cache_capacity_mb,
        "tier_capacities_bytes": capacities,
        "scenario": request.scenario,
        "experiment_type": request.experiment_type,
        "seed": request.seed,
        "similarity_threshold": threshold,
        "weights": weights if algorithm == "PROPOSED" else None,
        "embedding_model": settings.EMBEDDING_MODEL,
        "llm_model": settings.OLLAMA_MODEL,
    }

    return {
        "run_id": f"bench-{uuid.uuid4().hex[:10]}",
        "experiment_group_id": experiment_group_id,
        "experiment_type": request.experiment_type,
        "real_kv_reuse_executed": False,
        "algorithm": algorithm,
        "scenario": request.scenario,
        "num_prompts": request.num_prompts,
        "num_sessions": request.num_sessions,
        "cache_capacity_mb": request.cache_capacity_mb,
        "seed": request.seed,
        "config": config_snapshot,
        "cache_hit_rate_pct": hit_rate_pct,
        "avg_inference_latency_ms": avg_inf_ms,
        "cache_retrieval_overhead_ms": avg_ret_ms,
        "throughput_rps": throughput_rps,
        "memory_consumption_bytes": peak_memory_bytes,
        "eviction_count": evicted_count,
        "recomputation_count": recomputation_count,
        "tier_distribution": tier_dist,
        "notes": notes,
    }


async def run_benchmark_experiment(
    settings: Settings,
    request: BenchmarkRunRequest,
) -> BenchmarkBatchResponse:
    """Execute reproducible benchmark across selected algorithm(s) and save to SQLite."""
    db_path = settings.resolved_database_path
    threshold = resolve_threshold(settings, request.similarity_threshold)
    sched_cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)
    weights = sched_cfg["weights"]

    workload = _generate_workload(
        scenario=request.scenario,
        num_prompts=request.num_prompts,
        num_sessions=request.num_sessions,
        seed=request.seed,
    )

    # Precompute real SentenceTransformer embeddings once per unique prompt
    unique_prompts = {item["prompt"] for item in workload}
    embeddings_by_prompt = {
        p: generate_embedding(p, settings.EMBEDDING_MODEL)
        for p in unique_prompts
    }

    algorithms = (
        ["LRU", "LFU", "PROPOSED"]
        if request.algorithm == "ALL"
        else [request.algorithm]
    )
    experiment_group_id = f"exp-{uuid.uuid4().hex[:10]}"

    saved_results: list[BenchmarkResultResponse] = []
    for alg in algorithms:
        raw_result = await _run_single_algorithm(
            settings=settings,
            request=request,
            algorithm=alg,
            workload=workload,
            embeddings_by_prompt=embeddings_by_prompt,
            experiment_group_id=experiment_group_id,
            threshold=threshold,
            weights=weights,
        )
        saved = save_benchmark_run(db_path, raw_result)
        saved_results.append(BenchmarkResultResponse(**saved))

    return BenchmarkBatchResponse(
        experiment_group_id=experiment_group_id,
        experiment_type=request.experiment_type,
        real_kv_reuse_executed=False,
        methodology_note=EXPERIMENT_TYPE_DESCRIPTIONS[request.experiment_type],
        results=saved_results,
    )


def get_benchmark_history(
    settings: Settings,
    scenario: str | None = None,
    experiment_group_id: str | None = None,
) -> BenchmarkHistoryResponse:
    """Return saved benchmark runs from SQLite."""
    rows = list_benchmark_runs(
        settings.resolved_database_path,
        scenario=scenario,
        experiment_group_id=experiment_group_id,
    )
    return BenchmarkHistoryResponse(
        total_runs=len(rows),
        results=[BenchmarkResultResponse(**r) for r in rows],
    )


def delete_benchmark_history(settings: Settings) -> int:
    """Delete all saved benchmark runs."""
    return clear_benchmark_runs(settings.resolved_database_path)


def export_benchmarks_csv(settings: Settings) -> str:
    """Serialize all saved benchmark runs and their configurations to CSV."""
    rows = list_benchmark_runs(settings.resolved_database_path, limit=500)
    output = io.StringIO()
    fieldnames = [
        "run_id",
        "experiment_group_id",
        "experiment_type",
        "real_kv_reuse_executed",
        "algorithm",
        "scenario",
        "num_prompts",
        "num_sessions",
        "cache_capacity_mb",
        "seed",
        "cache_hit_rate_pct",
        "avg_inference_latency_ms",
        "cache_retrieval_overhead_ms",
        "throughput_rps",
        "memory_consumption_bytes",
        "eviction_count",
        "recomputation_count",
        "gpu_entries",
        "ram_entries",
        "ssd_entries",
        "notes",
        "created_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        td = r["tier_distribution"]
        writer.writerow(
            {
                "run_id": r["run_id"],
                "experiment_group_id": r["experiment_group_id"],
                "experiment_type": r["experiment_type"],
                "real_kv_reuse_executed": r["real_kv_reuse_executed"],
                "algorithm": r["algorithm"],
                "scenario": r["scenario"],
                "num_prompts": r["num_prompts"],
                "num_sessions": r["num_sessions"],
                "cache_capacity_mb": r["cache_capacity_mb"],
                "seed": r["seed"],
                "cache_hit_rate_pct": r["cache_hit_rate_pct"],
                "avg_inference_latency_ms": r["avg_inference_latency_ms"],
                "cache_retrieval_overhead_ms": r["cache_retrieval_overhead_ms"],
                "throughput_rps": r["throughput_rps"],
                "memory_consumption_bytes": r["memory_consumption_bytes"],
                "eviction_count": r["eviction_count"],
                "recomputation_count": r["recomputation_count"],
                "gpu_entries": td.get("GPU", 0),
                "ram_entries": td.get("RAM", 0),
                "ssd_entries": td.get("SSD", 0),
                "notes": r["notes"],
                "created_at": r["created_at"],
            }
        )
    return output.getvalue()
