"""Pydantic schemas for Phase 6 reproducible evaluation and benchmarking."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

BenchmarkScenario = Literal[
    "repeated_identical",
    "semantically_similar",
    "unrelated_prompts",
    "varying_lengths",
    "constrained_capacities",
    "skewed_frequencies",
]

BenchmarkAlgorithmSelection = Literal["ALL", "LRU", "LFU", "PROPOSED"]
ExperimentType = Literal["simulated_scheduling", "actual_inference"]

EXPERIMENT_TYPE_DESCRIPTIONS = {
    "simulated_scheduling": (
        "Simulated Scheduling Experiment: Evaluates LRU, LFU, and Proposed Utility algorithms "
        "on a reproducible trace using real all-MiniLM-L6-v2 embeddings, strict 6-rule KV compatibility, "
        "and analytical prefill/tier latencies. No live Ollama generation or real GPU KV tensor reuse."
    ),
    "actual_inference": (
        "Actual Inference Experiment (Ollama): Sends each benchmark prompt to local Ollama (llama3.2:1b) "
        "to measure real wall-clock LLM inference latency and throughput alongside simulated KV scheduling. "
        "Ollama does not expose raw KV tensors, so real KV tensor reuse is not executed."
    ),
    "real_kv_reuse": (
        "Real KV-Cache Reuse Experiment: Requires an in-process tensor backend exposing past_key_values; "
        "unavailable over Ollama HTTP API."
    ),
}


class BenchmarkRunRequest(BaseModel):
    """Reproducible benchmark configuration submitted by the user."""

    num_prompts: int = Field(default=12, ge=3, le=100)
    num_sessions: int = Field(default=3, ge=1, le=20)
    cache_capacity_mb: float = Field(default=1.2, ge=0.2, le=128.0)
    algorithm: BenchmarkAlgorithmSelection = "ALL"
    scenario: BenchmarkScenario = "semantically_similar"
    experiment_type: ExperimentType = "simulated_scheduling"
    seed: int = Field(default=42, ge=0, le=999999)
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class BenchmarkResultResponse(BaseModel):
    """Single algorithm benchmark run with full configuration for reproducibility."""

    run_id: str
    experiment_group_id: str
    experiment_type: ExperimentType
    real_kv_reuse_executed: bool = False
    algorithm: Literal["LRU", "LFU", "PROPOSED"]
    scenario: BenchmarkScenario
    num_prompts: int
    num_sessions: int
    cache_capacity_mb: float
    seed: int
    config: Dict[str, Any]
    cache_hit_rate_pct: float
    avg_inference_latency_ms: float
    cache_retrieval_overhead_ms: float
    throughput_rps: float
    memory_consumption_bytes: int
    eviction_count: int
    recomputation_count: int
    tier_distribution: Dict[str, int]
    notes: str
    created_at: str


class BenchmarkBatchResponse(BaseModel):
    """Response returned after executing one or more benchmark algorithm runs."""

    experiment_group_id: str
    experiment_type: ExperimentType
    real_kv_reuse_executed: bool = False
    methodology_note: str
    results: List[BenchmarkResultResponse]


class BenchmarkHistoryResponse(BaseModel):
    """List of saved benchmark runs from SQLite."""

    total_runs: int
    methodology_notes: Dict[str, str] = EXPERIMENT_TYPE_DESCRIPTIONS
    results: List[BenchmarkResultResponse]
