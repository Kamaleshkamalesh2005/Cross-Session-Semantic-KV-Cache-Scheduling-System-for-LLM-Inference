"""Core KV-cache lifecycle manager integrating storage, compatibility, and scheduling."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.database.cache_repository import (
    get_cache_entry,
    get_scheduler_config,
    insert_cache_entry,
    list_cache_entries,
    record_cache_event,
    save_scheduler_config,
    update_cache_entry,
)
from app.models.cache import (
    SIMULATED_MODE_NOTICE,
    CacheEntryResponse,
    CacheEvictRequest,
    CacheEvictResponse,
    CacheMigrateRequest,
    CacheMigrateResponse,
    CompatibilityCheckRequest,
    CompatibilityCheckResponse,
    SchedulerConfigResponse,
    SchedulerUpdateRequest,
    SchedulerWeights,
    SchedulingDecisionSummary,
)
from app.services.cache_compatibility import (
    build_incoming_context,
    validate_kv_compatibility,
)
from app.services.cache_scheduler import (
    FORMULA_MARKDOWN,
    NORMALIZATION_NOTES,
    assign_tiers_by_capacity,
    compute_popularity_trend,
    select_eviction_victims,
)
from app.services.cache_storage import (
    build_kv_descriptor,
    get_tier_capacities_bytes,
    remove_cold_ssd_artifact,
    sync_tier_storage_artifact,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_scheduler_settings(settings: Settings) -> SchedulerConfigResponse:
    """Return active scheduler algorithm, weights, and documented utility formula."""
    cfg = get_scheduler_config(
        settings.resolved_database_path,
        settings.CACHE_SCHEDULER_ALGORITHM,
    )
    return SchedulerConfigResponse(
        algorithm=cfg["algorithm"],
        weights=SchedulerWeights(**cfg["weights"]),
        formula_markdown=FORMULA_MARKDOWN,
        normalization_notes=NORMALIZATION_NOTES,
    )


def update_scheduler_settings(
    settings: Settings,
    payload: SchedulerUpdateRequest,
) -> SchedulerConfigResponse:
    """Persist new scheduler algorithm/weights and optionally rebalance all tiers."""
    db_path = settings.resolved_database_path
    weights_dict = payload.weights.model_dump() if payload.weights else None
    saved = save_scheduler_config(db_path, payload.algorithm, weights_dict)

    record_cache_event(
        db_path=db_path,
        event_type="scheduler_updated",
        algorithm=saved["algorithm"],
        reason=f"Switched active scheduler to {saved['algorithm']}.",
    )

    if payload.rebalance_now:
        rebalance_tiers(settings)

    return SchedulerConfigResponse(
        algorithm=saved["algorithm"],
        weights=SchedulerWeights(**saved["weights"]),
        formula_markdown=FORMULA_MARKDOWN,
        normalization_notes=NORMALIZATION_NOTES,
    )


def rebalance_tiers(settings: Settings) -> list[CacheEntryResponse]:
    """Re-score all active cache entries and assign GPU/RAM/SSD/EVICTED placements."""
    db_path = settings.resolved_database_path
    cold_dir = settings.resolved_cold_storage_dir
    active_entries = list_cache_entries(db_path, include_evicted=False)
    if not active_entries:
        return []

    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)
    capacities = get_tier_capacities_bytes(settings)
    assignments = assign_tiers_by_capacity(
        entries=active_entries,
        algorithm=cfg["algorithm"],
        capacities=capacities,
        weights=cfg["weights"],
    )

    updated_responses: list[CacheEntryResponse] = []
    for entry, new_tier, utility_score, reason in assignments:
        old_tier = entry["storage_tier"]
        new_cold_path = (
            sync_tier_storage_artifact(cold_dir, entry, new_tier)
            if new_tier != "EVICTED"
            else None
        )
        if new_tier == "EVICTED":
            remove_cold_ssd_artifact(entry.get("cold_file_path"))

        updated = update_cache_entry(
            db_path,
            entry["cache_id"],
            {
                "storage_tier": new_tier,
                "last_utility_score": utility_score,
                "scheduling_reason": reason,
                "cold_file_path": new_cold_path,
            },
        )
        if old_tier != new_tier:
            record_cache_event(
                db_path=db_path,
                cache_id=entry["cache_id"],
                event_type="evict" if new_tier == "EVICTED" else "tier_rebalance",
                algorithm=cfg["algorithm"],
                from_tier=old_tier,
                to_tier=new_tier,
                reason=reason,
            )
        updated_responses.append(CacheEntryResponse(**updated))

    return updated_responses


def check_entry_compatibility(
    settings: Settings,
    payload: CompatibilityCheckRequest,
) -> CompatibilityCheckResponse:
    """Validate 6-part KV compatibility for a given cache_id and incoming prompt."""
    db_path = settings.resolved_database_path
    cached = get_cache_entry(db_path, payload.cache_id)
    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)

    overrides = {
        "model_id": payload.model_id,
        "model_revision": payload.model_revision,
        "tokenizer_id": payload.tokenizer_id,
        "tokenizer_version": payload.tokenizer_version,
        "position_offset": payload.position_offset,
        "attention_mode": payload.attention_mode,
        "system_prompt_hash": payload.system_prompt_hash,
        "num_layers": payload.num_layers,
        "num_kv_heads": payload.num_kv_heads,
        "head_dim": payload.head_dim,
        "dtype": payload.dtype,
        "kv_layout": payload.kv_layout,
    }
    incoming = build_incoming_context(payload.incoming_prompt, settings, overrides=overrides)
    result = validate_kv_compatibility(
        incoming=incoming,
        cached_entry=cached,
        min_prefix_tokens=settings.CACHE_MIN_PREFIX_TOKENS,
    )

    record_cache_event(
        db_path=db_path,
        cache_id=cached["cache_id"],
        event_type="compatibility_check",
        algorithm=cfg["algorithm"],
        compatibility_result="compatible" if result.is_compatible else "incompatible",
        reason=result.summary_reason,
    )
    return result


def evict_entries(settings: Settings, payload: CacheEvictRequest) -> CacheEvictResponse:
    """Evict either a specific cache_id or policy-selected victims from a tier."""
    db_path = settings.resolved_database_path
    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)

    victims: list[dict[str, Any]] = []
    if payload.cache_id:
        target = get_cache_entry(db_path, payload.cache_id)
        if target["storage_tier"] == "EVICTED":
            raise AppError(
                message=f"Cache entry '{payload.cache_id}' is already evicted.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="already_evicted",
            )
        victims = [target]
        evict_reason = f"Manual eviction requested for cache_id '{payload.cache_id}'."
    else:
        pool = list_cache_entries(db_path, tier=payload.tier, include_evicted=False)
        if not pool:
            return CacheEvictResponse(
                algorithm=cfg["algorithm"],
                evicted_ids=[],
                freed_bytes=0,
                reason="No active cache entries available to evict.",
            )
        scored_victims = select_eviction_victims(
            entries=pool,
            algorithm=cfg["algorithm"],
            count=payload.count,
            weights=cfg["weights"],
        )
        victims = [v.entry for v in scored_victims]
        evict_reason = f"Policy eviction using {cfg['algorithm']}: {scored_victims[0].reason}"

    evicted_ids: list[str] = []
    freed_bytes = 0
    for victim in victims:
        old_tier = victim["storage_tier"]
        remove_cold_ssd_artifact(victim.get("cold_file_path"))
        update_cache_entry(
            db_path,
            victim["cache_id"],
            {
                "storage_tier": "EVICTED",
                "cold_file_path": None,
                "scheduling_reason": evict_reason,
            },
        )
        record_cache_event(
            db_path=db_path,
            cache_id=victim["cache_id"],
            event_type="evict",
            algorithm=cfg["algorithm"],
            from_tier=old_tier,
            to_tier="EVICTED",
            reason=evict_reason,
        )
        evicted_ids.append(victim["cache_id"])
        freed_bytes += int(victim["cache_size_bytes"])

    return CacheEvictResponse(
        algorithm=cfg["algorithm"],
        evicted_ids=evicted_ids,
        freed_bytes=freed_bytes,
        reason=evict_reason,
    )


def migrate_entry_tier(
    settings: Settings,
    payload: CacheMigrateRequest,
) -> CacheMigrateResponse:
    """Migrate a specific cache entry between GPU/RAM/SSD or rebalance all tiers."""
    db_path = settings.resolved_database_path
    cold_dir = settings.resolved_cold_storage_dir
    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)

    if payload.rebalance_all or not payload.cache_id:
        updated = rebalance_tiers(settings)
        return CacheMigrateResponse(
            algorithm=cfg["algorithm"],
            migrated_count=len(updated),
            updated_entries=updated,
            reason=f"Rebalanced {len(updated)} active cache entries across GPU/RAM/SSD using {cfg['algorithm']}.",
        )

    if not payload.target_tier:
        raise AppError(
            message="target_tier is required when migrating a specific cache_id.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="missing_target_tier",
        )

    entry = get_cache_entry(db_path, payload.cache_id)
    old_tier = entry["storage_tier"]
    target_tier = payload.target_tier
    if old_tier == target_tier:
        return CacheMigrateResponse(
            algorithm=cfg["algorithm"],
            migrated_count=0,
            updated_entries=[CacheEntryResponse(**entry)],
            reason=f"Entry '{entry['cache_id']}' is already stored in {target_tier}.",
        )

    capacities = get_tier_capacities_bytes(settings)
    tier_pool = [
        e for e in list_cache_entries(db_path, tier=target_tier, include_evicted=False)
        if e["cache_id"] != entry["cache_id"]
    ]
    used_in_target = sum(int(e["cache_size_bytes"]) for e in tier_pool)
    needed = int(entry["cache_size_bytes"])

    if needed > capacities[target_tier]:
        raise AppError(
            message=f"Entry size ({needed} bytes) exceeds {target_tier} capacity ({capacities[target_tier]} bytes).",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="tier_capacity_exceeded",
        )

    # Free space in target tier by demoting lowest-priority entries to next colder tier (or EVICTED)
    fallback_tier = "RAM" if target_tier == "GPU" else ("SSD" if target_tier == "RAM" else "EVICTED")
    if used_in_target + needed > capacities[target_tier] and tier_pool:
        victims = select_eviction_victims(
            entries=tier_pool,
            algorithm=cfg["algorithm"],
            count=len(tier_pool),
            weights=cfg["weights"],
        )
        for v in victims:
            if used_in_target + needed <= capacities[target_tier]:
                break
            v_entry = v.entry
            v_cold = sync_tier_storage_artifact(cold_dir, v_entry, fallback_tier) if fallback_tier != "EVICTED" else None
            if fallback_tier == "EVICTED":
                remove_cold_ssd_artifact(v_entry.get("cold_file_path"))
            demote_reason = f"Demoted from {target_tier} to {fallback_tier} by {cfg['algorithm']} to make room for '{entry['cache_id'][:8]}'."
            update_cache_entry(
                db_path,
                v_entry["cache_id"],
                {
                    "storage_tier": fallback_tier,
                    "cold_file_path": v_cold,
                    "scheduling_reason": demote_reason,
                },
            )
            record_cache_event(
                db_path=db_path,
                cache_id=v_entry["cache_id"],
                event_type="evict" if fallback_tier == "EVICTED" else "tier_demote",
                algorithm=cfg["algorithm"],
                from_tier=target_tier,
                to_tier=fallback_tier,
                reason=demote_reason,
            )
            used_in_target -= int(v_entry["cache_size_bytes"])

    new_cold_path = sync_tier_storage_artifact(cold_dir, entry, target_tier)
    reason = f"Migrated from {old_tier} to {target_tier} ({cfg['algorithm']} management)."
    updated = update_cache_entry(
        db_path,
        entry["cache_id"],
        {
            "storage_tier": target_tier,
            "cold_file_path": new_cold_path,
            "scheduling_reason": reason,
        },
    )
    record_cache_event(
        db_path=db_path,
        cache_id=entry["cache_id"],
        event_type="tier_migrate",
        algorithm=cfg["algorithm"],
        from_tier=old_tier,
        to_tier=target_tier,
        reason=reason,
    )

    return CacheMigrateResponse(
        algorithm=cfg["algorithm"],
        migrated_count=1,
        updated_entries=[CacheEntryResponse(**updated)],
        reason=reason,
    )


def schedule_prompt_kv_entry(
    settings: Settings,
    prompt: str,
    session_id: Optional[str],
    prompt_id: Optional[str],
    measured_latency_ms: Optional[float],
    semantic_matches: Optional[list[dict[str, Any]]] = None,
) -> SchedulingDecisionSummary:
    """Evaluate compatibility against candidates, update/register KV entry, and schedule tier."""
    db_path = settings.resolved_database_path
    cfg = get_scheduler_config(db_path, settings.CACHE_SCHEDULER_ALGORITHM)
    algorithm = cfg["algorithm"]

    descriptor = build_kv_descriptor(
        prompt=prompt,
        settings=settings,
        measured_latency_ms=measured_latency_ms,
    )
    incoming_ctx = build_incoming_context(prompt, settings)
    active_entries = list_cache_entries(db_path, include_evicted=False)

    # 1. Check if an existing active entry shares an exact prefix hash & passes all 6 KV checks
    exact_match_entry: Optional[dict[str, Any]] = None
    for candidate in active_entries:
        if candidate["prefix_hash"] == descriptor.prefix_hash:
            compat = validate_kv_compatibility(
                incoming=incoming_ctx,
                cached_entry=candidate,
                min_prefix_tokens=settings.CACHE_MIN_PREFIX_TOKENS,
            )
            if compat.is_compatible:
                exact_match_entry = candidate
                break

    now_iso = _utc_now_iso()
    now_ts = datetime.now(timezone.utc).timestamp()

    if exact_match_entry is not None:
        recent_list = list(exact_match_entry["recent_access_timestamps"]) + [now_iso]
        recent_list = recent_list[-20:]
        new_trend = compute_popularity_trend(
            recent_timestamps=recent_list,
            previous_trend=exact_match_entry["popularity_trend"],
            now_ts=now_ts,
        )
        new_freq = int(exact_match_entry["access_frequency"]) + 1
        update_cache_entry(
            db_path,
            exact_match_entry["cache_id"],
            {
                "last_accessed_at": now_iso,
                "access_frequency": new_freq,
                "recent_access_timestamps": recent_list,
                "popularity_trend": new_trend,
                "compatibility_status": "validated_simulated",
            },
        )
        record_cache_event(
            db_path=db_path,
            cache_id=exact_match_entry["cache_id"],
            event_type="compatibility_check",
            algorithm=algorithm,
            compatibility_result="compatible_simulated",
            reason=(
                f"Exact prefix and inference-state match validated in simulated KV mode "
                f"(hits={new_freq})."
            ),
        )
        rebalance_tiers(settings)
        refreshed = get_cache_entry(db_path, exact_match_entry["cache_id"])
        top_sem = semantic_matches[0] if semantic_matches else None
        return SchedulingDecisionSummary(
            selected_algorithm=algorithm,
            cache_id=refreshed["cache_id"],
            cache_candidate_id=exact_match_entry["cache_id"],
            cache_candidate_prompt=exact_match_entry["prompt_preview"],
            semantic_similarity=top_sem["similarity"] if top_sem else 1.0,
            compatibility_result="Compatible (Simulated KV Mode)",
            is_kv_compatible=True,
            selected_tier=refreshed["storage_tier"],
            scheduling_reason=refreshed["scheduling_reason"],
            utility_score=refreshed["last_utility_score"],
            execution_mode="simulated_kv_management",
            mode_notice=SIMULATED_MODE_NOTICE,
        )

    # 2. If semantic matches exist, explicitly validate top candidate and record honest rejection
    compat_result_label = "No Prior Candidate (Fresh Entry)"
    candidate_cache_id: Optional[str] = None
    candidate_prompt: Optional[str] = None
    candidate_similarity: Optional[float] = None

    if semantic_matches:
        top_sem = semantic_matches[0]
        candidate_similarity = float(top_sem["similarity"])
        candidate_prompt = top_sem["prompt"]
        # Find corresponding cache entry if any
        for entry in active_entries:
            if entry["prompt_id"] == top_sem["prompt_id"] or entry["prompt_preview"] == top_sem["prompt"][:160]:
                candidate_cache_id = entry["cache_id"]
                compat_check = validate_kv_compatibility(
                    incoming=incoming_ctx,
                    cached_entry=entry,
                    min_prefix_tokens=settings.CACHE_MIN_PREFIX_TOKENS,
                )
                compat_result_label = (
                    "Compatible (Simulated KV Mode)"
                    if compat_check.is_compatible
                    else f"Incompatible ({'; '.join(compat_check.rejection_reasons)})"
                )
                record_cache_event(
                    db_path=db_path,
                    cache_id=entry["cache_id"],
                    event_type="compatibility_check",
                    algorithm=algorithm,
                    compatibility_result="compatible" if compat_check.is_compatible else "incompatible",
                    reason=(
                        f"Semantic match {top_sem['similarity_percentage']:.1f}% evaluated: "
                        f"{compat_check.summary_reason}"
                    ),
                )
                break
        if candidate_cache_id is None:
            compat_result_label = (
                f"Semantic match {top_sem['similarity_percentage']:.1f}% (no active KV entry)"
            )

    # 3. Register new simulated KV-cache metadata entry and run scheduler placement
    cache_id = f"kv-{uuid.uuid4().hex[:12]}"
    new_entry = {
        "cache_id": cache_id,
        "session_id": session_id,
        "prompt_id": prompt_id,
        "prompt_preview": prompt.strip()[:160],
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
        "created_at": now_iso,
        "last_accessed_at": now_iso,
        "access_frequency": 1,
        "recent_access_timestamps": [now_iso],
        "popularity_trend": 0.5,
        "recomputation_cost_ms": descriptor.recomputation_cost_ms,
        "cache_size_bytes": descriptor.cache_size_bytes,
        "storage_tier": "GPU",
        "compatibility_status": "validated_simulated",
        "execution_mode": "simulated_kv_management",
        "last_utility_score": 0.0,
        "scheduling_reason": f"[{algorithm}] Pending tier placement.",
        "cold_file_path": None,
    }
    insert_cache_entry(db_path, new_entry)
    rebalance_tiers(settings)
    placed = get_cache_entry(db_path, cache_id)

    return SchedulingDecisionSummary(
        selected_algorithm=algorithm,
        cache_id=placed["cache_id"],
        cache_candidate_id=candidate_cache_id,
        cache_candidate_prompt=candidate_prompt,
        semantic_similarity=candidate_similarity,
        compatibility_result=compat_result_label,
        is_kv_compatible=False,
        selected_tier=placed["storage_tier"],
        scheduling_reason=placed["scheduling_reason"],
        utility_score=placed["last_utility_score"],
        execution_mode="simulated_kv_management",
        mode_notice=SIMULATED_MODE_NOTICE,
    )
