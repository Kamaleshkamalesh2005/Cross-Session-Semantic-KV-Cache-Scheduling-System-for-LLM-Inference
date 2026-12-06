"""KV-cache management, scheduling, migration, eviction, and compatibility endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.database.cache_repository import list_cache_entries
from app.models.cache import (
    ActiveCacheTier,
    CacheEntryResponse,
    CacheEvictRequest,
    CacheEvictResponse,
    CacheMigrateRequest,
    CacheMigrateResponse,
    CacheOverviewResponse,
    CompatibilityCheckRequest,
    CompatibilityCheckResponse,
    SchedulerConfigResponse,
    SchedulerUpdateRequest,
)
from app.services.cache_metrics import get_cache_overview
from app.services.kv_cache_manager import (
    check_entry_compatibility,
    evict_entries,
    get_scheduler_settings,
    migrate_entry_tier,
    update_scheduler_settings,
)

router = APIRouter(prefix="/cache", tags=["KV-Cache Scheduling"])


@router.get(
    "/overview",
    response_model=CacheOverviewResponse,
    summary="Get 3-tier KV-cache occupancy, scheduler state, and recent events",
)
def get_overview(settings: Settings = Depends(get_settings)) -> CacheOverviewResponse:
    """Return real GPU/RAM/SSD tier metrics and simulated KV-management status."""
    return get_cache_overview(settings)


@router.get(
    "/entries",
    response_model=List[CacheEntryResponse],
    summary="List KV-cache metadata entries",
)
def get_entries(
    tier: Optional[ActiveCacheTier] = Query(default=None),
    session_id: Optional[str] = Query(default=None),
    include_evicted: bool = Query(default=False),
    settings: Settings = Depends(get_settings),
) -> List[CacheEntryResponse]:
    """Return stored KV-cache metadata entries filtered by tier or session."""
    rows = list_cache_entries(
        settings.resolved_database_path,
        tier=tier,
        session_id=session_id,
        include_evicted=include_evicted,
    )
    return [CacheEntryResponse(**row) for row in rows]


@router.get(
    "/scheduler",
    response_model=SchedulerConfigResponse,
    summary="Get active scheduling algorithm, weights, and documented utility formula",
)
def get_scheduler(settings: Settings = Depends(get_settings)) -> SchedulerConfigResponse:
    """Return active scheduler algorithm (LRU, LFU, or PROPOSED) and formula."""
    return get_scheduler_settings(settings)


@router.put(
    "/scheduler",
    response_model=SchedulerConfigResponse,
    summary="Switch scheduling algorithm or update utility weights",
)
def put_scheduler(
    payload: SchedulerUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> SchedulerConfigResponse:
    """Persist new scheduler algorithm/weights and optionally rebalance tiers."""
    return update_scheduler_settings(settings, payload)


@router.post(
    "/evict",
    response_model=CacheEvictResponse,
    summary="Evict a specific cache entry or run policy eviction",
)
def post_evict(
    payload: CacheEvictRequest,
    settings: Settings = Depends(get_settings),
) -> CacheEvictResponse:
    """Evict target entry or lowest-priority entries under active scheduler."""
    return evict_entries(settings, payload)


@router.post(
    "/migrate",
    response_model=CacheMigrateResponse,
    summary="Migrate an entry between GPU/RAM/SSD or rebalance all tiers",
)
def post_migrate(
    payload: CacheMigrateRequest,
    settings: Settings = Depends(get_settings),
) -> CacheMigrateResponse:
    """Migrate a cache entry to a target memory tier or run full rebalancing."""
    return migrate_entry_tier(settings, payload)


@router.post(
    "/compatibility-check",
    response_model=CompatibilityCheckResponse,
    summary="Validate 6-rule KV-cache compatibility for an incoming prompt",
)
def post_compatibility_check(
    payload: CompatibilityCheckRequest,
    settings: Settings = Depends(get_settings),
) -> CompatibilityCheckResponse:
    """Validate model, tokenizer, exact token prefix, position/attention, tensor config, and state."""
    return check_entry_compatibility(settings, payload)
