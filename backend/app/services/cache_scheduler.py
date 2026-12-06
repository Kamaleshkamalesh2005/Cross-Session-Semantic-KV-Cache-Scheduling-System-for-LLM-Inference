"""KV-cache scheduling algorithms: LRU, LFU, and Proposed Utility-Based Scheduler.

Documented Proposed Utility Formula:
    U(i) = w_F * F_norm(i) + w_R * R_norm(i) + w_C * C_norm(i) + w_T * T_norm(i) - w_S * S_norm(i)

Where every parameter is normalized into [0, 1] across the active cache pool:
    - F_norm(i) = log(1 + freq_i) / max_j log(1 + freq_j)           [Access frequency]
    - R_norm(i) = exp(-lambda * idle_seconds_i)                      [Recency decay]
    - C_norm(i) = cost_i / max_j cost_j                              [Recomputation cost]
    - T_norm(i) = clamp(trend_i, 0, 1) / max(1, max_j trend_j)       [Popularity trend]
    - S_norm(i) = size_bytes_i / max_j size_bytes_j                  [Cache size penalty]
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any, Optional

from app.database.cache_repository import DEFAULT_SCHEDULER_WEIGHTS

FORMULA_MARKDOWN = (
    "U(i) = w_F * F_norm(i) + w_R * R_norm(i) + w_C * C_norm(i) "
    "+ w_T * T_norm(i) - w_S * S_norm(i)"
)

NORMALIZATION_NOTES = [
    "F_norm(i) = log(1 + access_frequency_i) / max_j log(1 + access_frequency_j)",
    "R_norm(i) = exp(-lambda * elapsed_seconds_since_last_access_i)",
    "C_norm(i) = recomputation_cost_ms_i / max_j recomputation_cost_ms_j",
    "T_norm(i) = normalized popularity trend EMA + sliding-window hit velocity in [0, 1]",
    "S_norm(i) = cache_size_bytes_i / max_j cache_size_bytes_j (penalizes oversized entries)",
]


@dataclass
class ScoredEntry:
    """Entry paired with its computed priority score, utility breakdown, and explanation."""

    entry: dict[str, Any]
    priority_score: float
    utility_score: float
    reason: str


def _parse_iso_timestamp(ts: str) -> float:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def compute_popularity_trend(
    recent_timestamps: list[str],
    previous_trend: float,
    now_ts: float,
    window_seconds: float = 300.0,
) -> float:
    """Update popularity trend in [0, 1] using sliding-window hit velocity + EMA."""
    recent_hits = sum(
        1 for ts in recent_timestamps
        if (now_ts - _parse_iso_timestamp(ts)) <= window_seconds
    )
    instant_velocity = 1.0 - math.exp(-0.5 * recent_hits)
    blended = 0.6 * instant_velocity + 0.4 * float(previous_trend)
    return round(max(0.0, min(1.0, blended)), 4)


def score_entries(
    entries: list[dict[str, Any]],
    algorithm: str,
    weights: Optional[dict[str, float]] = None,
    now_ts: Optional[float] = None,
) -> list[ScoredEntry]:
    """Score and rank active entries descending according to LRU, LFU, or PROPOSED."""
    if not entries:
        return []

    resolved_now = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()
    w = {**DEFAULT_SCHEDULER_WEIGHTS, **(weights or {})}

    if algorithm == "LRU":
        scored: list[ScoredEntry] = []
        min_ts = min(_parse_iso_timestamp(e["last_accessed_at"]) for e in entries)
        max_ts = max(_parse_iso_timestamp(e["last_accessed_at"]) for e in entries)
        span = max(1e-6, max_ts - min_ts)
        for entry in entries:
            ts = _parse_iso_timestamp(entry["last_accessed_at"])
            norm_recency = round((ts - min_ts) / span, 4) if max_ts > min_ts else 1.0
            idle_s = max(0.0, resolved_now - ts)
            scored.append(
                ScoredEntry(
                    entry=entry,
                    priority_score=ts,
                    utility_score=norm_recency,
                    reason=f"LRU priority based on last access ({idle_s:.1f}s idle).",
                )
            )
        scored.sort(key=lambda item: item.priority_score, reverse=True)
        return scored

    if algorithm == "LFU":
        max_freq = max(int(e["access_frequency"]) for e in entries)
        scored = []
        for entry in entries:
            freq = int(entry["access_frequency"])
            ts = _parse_iso_timestamp(entry["last_accessed_at"])
            norm_freq = round(freq / max(1, max_freq), 4)
            # Break frequency ties by recency
            priority = freq + (ts * 1e-12)
            scored.append(
                ScoredEntry(
                    entry=entry,
                    priority_score=priority,
                    utility_score=norm_freq,
                    reason=f"LFU priority based on access frequency ({freq} hits).",
                )
            )
        scored.sort(key=lambda item: (item.entry["access_frequency"], _parse_iso_timestamp(item.entry["last_accessed_at"])), reverse=True)
        return scored

    # PROPOSED: Utility-Based Multi-Factor Normalized Scheduler
    max_log_freq = max(math.log1p(int(e["access_frequency"])) for e in entries) or 1.0
    max_cost = max(float(e["recomputation_cost_ms"]) for e in entries) or 1.0
    max_size = max(int(e["cache_size_bytes"]) for e in entries) or 1
    max_trend = max(float(e.get("popularity_trend", 0.5)) for e in entries) or 1.0
    lam = float(w["recency_decay_lambda"])

    scored = []
    for entry in entries:
        freq_norm = math.log1p(int(entry["access_frequency"])) / max_log_freq
        idle_s = max(0.0, resolved_now - _parse_iso_timestamp(entry["last_accessed_at"]))
        recency_norm = math.exp(-lam * idle_s)
        cost_norm = float(entry["recomputation_cost_ms"]) / max_cost
        trend_norm = max(0.0, float(entry.get("popularity_trend", 0.5))) / max(1.0, max_trend)
        size_norm = int(entry["cache_size_bytes"]) / max_size

        utility = (
            float(w["w_frequency"]) * freq_norm
            + float(w["w_recency"]) * recency_norm
            + float(w["w_recomputation_cost"]) * cost_norm
            + float(w["w_popularity_trend"]) * trend_norm
            - float(w["w_size_penalty"]) * size_norm
        )
        utility_rounded = round(utility, 4)

        reason = (
            f"Utility {utility_rounded:.3f} "
            f"(F={freq_norm:.2f}, R={recency_norm:.2f}, "
            f"C={cost_norm:.2f}, T={trend_norm:.2f}, S_pen={size_norm:.2f})"
        )
        scored.append(
            ScoredEntry(
                entry=entry,
                priority_score=utility,
                utility_score=utility_rounded,
                reason=reason,
            )
        )

    scored.sort(
        key=lambda item: (
            item.priority_score,
            _parse_iso_timestamp(item.entry["last_accessed_at"]),
        ),
        reverse=True,
    )
    return scored


def assign_tiers_by_capacity(
    entries: list[dict[str, Any]],
    algorithm: str,
    capacities: dict[str, int],
    weights: Optional[dict[str, float]] = None,
    now_ts: Optional[float] = None,
) -> list[tuple[dict[str, Any], str, float, str]]:
    """Rank active entries and assign them to GPU (Hot), RAM (Warm), SSD (Cold), or EVICTED."""
    ranked = score_entries(entries, algorithm=algorithm, weights=weights, now_ts=now_ts)
    used = {"GPU": 0, "RAM": 0, "SSD": 0}
    assignments: list[tuple[dict[str, Any], str, float, str]] = []

    for item in ranked:
        size_b = int(item.entry["cache_size_bytes"])
        if used["GPU"] + size_b <= capacities["GPU"]:
            used["GPU"] += size_b
            tier = "GPU"
            tier_label = "GPU Hot Cache"
        elif used["RAM"] + size_b <= capacities["RAM"]:
            used["RAM"] += size_b
            tier = "RAM"
            tier_label = "Host RAM Warm Cache"
        elif used["SSD"] + size_b <= capacities["SSD"]:
            used["SSD"] += size_b
            tier = "SSD"
            tier_label = "SSD Cold Cache"
        else:
            tier = "EVICTED"
            tier_label = "Evicted (all tier capacities exceeded)"

        full_reason = f"[{algorithm}] Placed in {tier_label} — {item.reason}"
        assignments.append((item.entry, tier, item.utility_score, full_reason))

    return assignments


def select_eviction_victims(
    entries: list[dict[str, Any]],
    algorithm: str,
    count: int = 1,
    weights: Optional[dict[str, float]] = None,
    now_ts: Optional[float] = None,
) -> list[ScoredEntry]:
    """Select the lowest-priority entries to evict according to the active algorithm."""
    ranked = score_entries(entries, algorithm=algorithm, weights=weights, now_ts=now_ts)
    if not ranked:
        return []
    # Lowest priority items are at the tail of ranked
    victims = list(reversed(ranked))[:count]
    return victims
