"""Cache tier occupancy, hit rate, hardware check, and scheduling metrics service."""

import torch

from app.core.config import Settings
from app.database.cache_repository import (
    get_scheduler_config,
    list_cache_entries,
    list_cache_events,
)
from app.models.cache import (
    SIMULATED_MODE_NOTICE,
    CacheEventResponse,
    CacheOverviewResponse,
    SchedulerWeights,
    TierSummary,
)
from app.services.cache_storage import get_tier_capacities_bytes

TIER_LABELS = {
    "GPU": "GPU Memory (Hot Cache)",
    "RAM": "Host RAM (Warm Cache)",
    "SSD": "SSD Storage (Cold Cache)",
}

TIER_TEMPERATURE = {
    "GPU": "Hot Cache",
    "RAM": "Warm Cache",
    "SSD": "Cold Cache",
}


def _check_hardware_metrics_availability() -> tuple[bool, str]:
    """Check whether real GPU hardware telemetry is available without inventing stats."""
    if torch.cuda.is_available():
        try:
            device_name = torch.cuda.get_device_name(0)
            return True, f"CUDA GPU detected: {device_name}"
        except Exception:
            pass
    return False, "Hardware metrics unavailable"


def get_cache_overview(settings: Settings) -> CacheOverviewResponse:
    """Compute real tier occupancy, compatibility stats, hit rate, and recent cache events."""
    db_path = settings.resolved_database_path
    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)
    all_entries = list_cache_entries(db_path, include_evicted=True)
    capacities = get_tier_capacities_bytes(settings)
    events = list_cache_events(db_path, limit=25)

    active_entries = [e for e in all_entries if e["storage_tier"] != "EVICTED"]
    evicted_count = len(all_entries) - len(active_entries)

    tiers: list[TierSummary] = []
    tier_dist = {"GPU": 0, "RAM": 0, "SSD": 0, "EVICTED": evicted_count}

    for tier_name in ("GPU", "RAM", "SSD"):
        tier_items = [e for e in active_entries if e["storage_tier"] == tier_name]
        used_bytes = sum(int(e["cache_size_bytes"]) for e in tier_items)
        cap_bytes = capacities[tier_name]
        free_bytes = max(0, cap_bytes - used_bytes)
        util_pct = round((used_bytes / cap_bytes) * 100.0, 2) if cap_bytes > 0 else 0.0
        tier_dist[tier_name] = len(tier_items)
        state_word = "Active" if len(tier_items) > 0 else "Standby"
        tiers.append(
            TierSummary(
                tier=tier_name,
                label=TIER_LABELS[tier_name],
                used_bytes=used_bytes,
                free_bytes=free_bytes,
                capacity_bytes=cap_bytes,
                utilization_pct=util_pct,
                entry_count=len(tier_items),
                tier_status=f"{TIER_TEMPERATURE[tier_name]} · {state_word}",
            )
        )

    all_events = list_cache_events(db_path, limit=500)
    compat_passed = sum(
        1 for ev in all_events
        if ev["event_type"] == "compatibility_check"
        and ev["compatibility_result"] in {"compatible", "compatible_simulated"}
    )
    compat_rejected = sum(
        1 for ev in all_events
        if ev["event_type"] == "compatibility_check"
        and ev["compatibility_result"] == "incompatible"
    )
    total_compat_checks = compat_passed + compat_rejected
    simulated_hit_rate_pct = (
        round((compat_passed / total_compat_checks) * 100.0, 2)
        if total_compat_checks > 0
        else 0.0
    )

    hw_available, hw_message = _check_hardware_metrics_availability()

    return CacheOverviewResponse(
        execution_mode="simulated_kv_management",
        mode_notice=SIMULATED_MODE_NOTICE,
        algorithm=cfg["algorithm"],
        weights=SchedulerWeights(**cfg["weights"]),
        tiers=tiers,
        total_active_entries=len(active_entries),
        total_evicted_entries=evicted_count,
        total_cache_hits=compat_passed,
        simulated_hit_rate_pct=simulated_hit_rate_pct,
        compatibility_checks_passed=compat_passed,
        compatibility_checks_rejected=compat_rejected,
        hardware_metrics_available=hw_available,
        hardware_status_message=hw_message,
        tier_distribution=tier_dist,
        recent_events=[CacheEventResponse(**ev) for ev in events],
    )
