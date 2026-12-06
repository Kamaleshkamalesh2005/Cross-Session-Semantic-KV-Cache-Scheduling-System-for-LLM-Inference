"""Pydantic schemas for Phase 4 KV-cache management, compatibility, and scheduling."""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

CacheTier = Literal["GPU", "RAM", "SSD", "EVICTED"]
ActiveCacheTier = Literal["GPU", "RAM", "SSD"]
SchedulerAlgorithm = Literal["LRU", "LFU", "PROPOSED"]

SIMULATED_MODE_NOTICE = (
    "Simulated KV-Cache Management Mode: Ollama HTTP API does not expose raw KV tensors. "
    "Entries track tokenized prefixes, computed tensor footprints, strict compatibility checks, "
    "and SQLite/SSD tier placement without claiming live Ollama KV tensor reuse."
)


class SchedulerWeights(BaseModel):
    """Configurable weights and decay rate for the Proposed Utility-Based Scheduler."""

    w_frequency: float = Field(default=0.25, ge=0.0, le=2.0)
    w_recency: float = Field(default=0.25, ge=0.0, le=2.0)
    w_recomputation_cost: float = Field(default=0.20, ge=0.0, le=2.0)
    w_popularity_trend: float = Field(default=0.15, ge=0.0, le=2.0)
    w_size_penalty: float = Field(default=0.15, ge=0.0, le=2.0)
    recency_decay_lambda: float = Field(default=0.005, ge=0.0001, le=1.0)


class TierSummary(BaseModel):
    """Capacity and utilization summary for one memory tier."""

    tier: ActiveCacheTier
    label: str
    used_bytes: int
    free_bytes: int
    capacity_bytes: int
    utilization_pct: float
    entry_count: int
    tier_status: str


class CacheEntryResponse(BaseModel):
    """Serialized KV-cache metadata record."""

    cache_id: str
    session_id: Optional[str] = None
    session_name: str = "Standalone"
    prompt_id: Optional[str] = None
    prompt_preview: str
    model_id: str
    model_revision: str
    tokenizer_id: str
    tokenizer_version: str
    token_ids: List[int]
    token_count: int
    prefix_hash: str
    num_layers: int
    num_kv_heads: int
    head_dim: int
    dtype: str
    kv_layout: str
    position_offset: int
    attention_mode: str
    system_prompt_hash: str
    max_seq_len: int
    created_at: str
    last_accessed_at: str
    access_frequency: int
    popularity_trend: float
    recomputation_cost_ms: float
    cache_size_bytes: int
    storage_tier: CacheTier
    compatibility_status: str
    execution_mode: str
    last_utility_score: float
    scheduling_reason: str
    cold_file_path: Optional[str] = None


class SchedulerConfigResponse(BaseModel):
    """Active scheduling algorithm, weights, and documented utility formula."""

    algorithm: SchedulerAlgorithm
    weights: SchedulerWeights
    formula_markdown: str
    normalization_notes: List[str]
    execution_mode: str = "simulated_kv_management"


class SchedulerUpdateRequest(BaseModel):
    """Request payload for updating the active scheduling algorithm or weights."""

    algorithm: SchedulerAlgorithm
    weights: Optional[SchedulerWeights] = None
    rebalance_now: bool = True


class CompatibilityCheckItem(BaseModel):
    """Individual validation rule result for KV-cache compatibility."""

    name: str
    passed: bool
    expected: str
    actual: str
    detail: str


class CompatibilityCheckRequest(BaseModel):
    """Validate whether an incoming inference context can reuse a cached KV entry."""

    cache_id: str
    incoming_prompt: str = Field(..., min_length=1, max_length=16000)
    model_id: Optional[str] = None
    model_revision: Optional[str] = None
    tokenizer_id: Optional[str] = None
    tokenizer_version: Optional[str] = None
    position_offset: int = 0
    attention_mode: str = "causal_sdpa"
    system_prompt_hash: Optional[str] = None
    num_layers: Optional[int] = None
    num_kv_heads: Optional[int] = None
    head_dim: Optional[int] = None
    dtype: Optional[str] = None
    kv_layout: Optional[str] = None


class CompatibilityCheckResponse(BaseModel):
    """Full 6-part KV-cache compatibility validation result."""

    cache_id: str
    incoming_prompt: str
    cached_prompt: str
    is_compatible: bool
    matched_prefix_tokens: int
    incoming_token_count: int
    cached_token_count: int
    prefix_match_ratio: float
    checks: List[CompatibilityCheckItem]
    rejection_reasons: List[str]
    summary_reason: str
    execution_mode: str = "simulated_kv_management"
    mode_notice: str = SIMULATED_MODE_NOTICE


class CacheEvictRequest(BaseModel):
    """Evict either a specific cache_id or run policy eviction in a target tier."""

    cache_id: Optional[str] = None
    tier: Optional[ActiveCacheTier] = None
    count: int = Field(default=1, ge=1, le=50)


class CacheEvictResponse(BaseModel):
    """Result of cache eviction."""

    algorithm: SchedulerAlgorithm
    evicted_ids: List[str]
    freed_bytes: int
    reason: str
    execution_mode: str = "simulated_kv_management"


class CacheMigrateRequest(BaseModel):
    """Migrate a specific cache entry to a target tier or rebalance all tiers."""

    cache_id: Optional[str] = None
    target_tier: Optional[ActiveCacheTier] = None
    rebalance_all: bool = False


class CacheMigrateResponse(BaseModel):
    """Result of tier migration or full rebalance."""

    algorithm: SchedulerAlgorithm
    migrated_count: int
    updated_entries: List[CacheEntryResponse]
    reason: str
    execution_mode: str = "simulated_kv_management"


class CacheEventResponse(BaseModel):
    """Logged cache scheduling or compatibility event."""

    id: str
    cache_id: Optional[str] = None
    event_type: str
    algorithm: str
    from_tier: Optional[str] = None
    to_tier: Optional[str] = None
    compatibility_result: Optional[str] = None
    reason: str
    created_at: str


class SchedulingDecisionSummary(BaseModel):
    """Explanation attached to chat turns and cache placement operations."""

    selected_algorithm: SchedulerAlgorithm
    cache_id: str
    cache_candidate_id: Optional[str] = None
    cache_candidate_prompt: Optional[str] = None
    semantic_similarity: Optional[float] = None
    compatibility_result: str
    is_kv_compatible: bool
    selected_tier: CacheTier
    scheduling_reason: str
    utility_score: float
    execution_mode: str = "simulated_kv_management"
    mode_notice: str = SIMULATED_MODE_NOTICE


class CacheOverviewResponse(BaseModel):
    """Comprehensive overview of 3-tier KV-cache usage, scheduler, and events."""

    execution_mode: str = "simulated_kv_management"
    mode_notice: str = SIMULATED_MODE_NOTICE
    algorithm: SchedulerAlgorithm
    weights: SchedulerWeights
    tiers: List[TierSummary]
    total_active_entries: int
    total_evicted_entries: int
    total_cache_hits: int
    simulated_hit_rate_pct: float
    compatibility_checks_passed: int
    compatibility_checks_rejected: int
    hardware_metrics_available: bool
    hardware_status_message: str
    tier_distribution: Dict[str, int]
    recent_events: List[CacheEventResponse]
