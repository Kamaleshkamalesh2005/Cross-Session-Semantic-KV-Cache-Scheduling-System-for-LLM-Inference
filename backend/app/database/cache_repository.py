"""SQLite repository for KV-cache metadata, scheduler config, and events."""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Optional
import uuid

from app.core.exceptions import DatabaseConnectionError, NotFoundError
from app.database.sqlite import get_db_connection

DEFAULT_SCHEDULER_WEIGHTS = {
    "w_frequency": 0.25,
    "w_recency": 0.25,
    "w_recomputation_cost": 0.20,
    "w_popularity_trend": 0.15,
    "w_size_penalty": 0.15,
    "recency_decay_lambda": 0.005,
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_scheduler_config(db_path: Path, default_algorithm: str = "PROPOSED") -> dict[str, Any]:
    """Read active scheduler algorithm and utility weights from system_metadata."""
    algorithm = default_algorithm
    weights = dict(DEFAULT_SCHEDULER_WEIGHTS)

    with get_db_connection(db_path) as conn:
        try:
            alg_row = conn.execute(
                "SELECT value FROM system_metadata WHERE key = 'cache_scheduler_algorithm';"
            ).fetchone()
            if alg_row is not None and alg_row["value"] in {"LRU", "LFU", "PROPOSED"}:
                algorithm = alg_row["value"]

            w_row = conn.execute(
                "SELECT value FROM system_metadata WHERE key = 'cache_scheduler_weights';"
            ).fetchone()
            if w_row is not None:
                parsed = json.loads(w_row["value"])
                if isinstance(parsed, dict):
                    for key in weights:
                        if key in parsed and isinstance(parsed[key], (int, float)):
                            weights[key] = float(parsed[key])
        except (sqlite3.Error, ValueError):
            pass

    return {"algorithm": algorithm, "weights": weights}


def save_scheduler_config(
    db_path: Path,
    algorithm: str,
    weights: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Persist active scheduler algorithm and utility weights into system_metadata."""
    current = get_scheduler_config(db_path, algorithm)
    merged_weights = dict(current["weights"])
    if weights:
        for key, val in weights.items():
            if key in merged_weights and val is not None:
                merged_weights[key] = float(val)

    now_iso = _utc_now_iso()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO system_metadata (key, value, updated_at)
                VALUES ('cache_scheduler_algorithm', ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at;
                """,
                (algorithm, now_iso),
            )
            conn.execute(
                """
                INSERT INTO system_metadata (key, value, updated_at)
                VALUES ('cache_scheduler_weights', ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at;
                """,
                (json.dumps(merged_weights), now_iso),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to persist cache scheduler configuration.",
                details=str(exc),
            ) from exc

    return {"algorithm": algorithm, "weights": merged_weights}


def insert_cache_entry(db_path: Path, entry: dict[str, Any]) -> dict[str, Any]:
    """Insert a new KV-cache metadata entry into SQLite."""
    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO kv_cache_entries (
                    cache_id, session_id, prompt_id, prompt_preview,
                    model_id, model_revision, tokenizer_id, tokenizer_version,
                    token_ids_json, token_count, prefix_hash,
                    num_layers, num_kv_heads, head_dim, dtype, kv_layout,
                    position_offset, attention_mode, system_prompt_hash, max_seq_len,
                    created_at, last_accessed_at, access_frequency,
                    recent_access_json, popularity_trend, recomputation_cost_ms,
                    cache_size_bytes, storage_tier, compatibility_status,
                    execution_mode, last_utility_score, scheduling_reason, cold_file_path
                )
                VALUES (
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?
                );
                """,
                (
                    entry["cache_id"],
                    entry.get("session_id"),
                    entry.get("prompt_id"),
                    entry["prompt_preview"],
                    entry["model_id"],
                    entry["model_revision"],
                    entry["tokenizer_id"],
                    entry["tokenizer_version"],
                    json.dumps(entry["token_ids"]),
                    entry["token_count"],
                    entry["prefix_hash"],
                    entry["num_layers"],
                    entry["num_kv_heads"],
                    entry["head_dim"],
                    entry["dtype"],
                    entry["kv_layout"],
                    entry.get("position_offset", 0),
                    entry["attention_mode"],
                    entry["system_prompt_hash"],
                    entry.get("max_seq_len", 8192),
                    entry["created_at"],
                    entry["last_accessed_at"],
                    entry["access_frequency"],
                    json.dumps(entry["recent_access_timestamps"]),
                    entry["popularity_trend"],
                    entry["recomputation_cost_ms"],
                    entry["cache_size_bytes"],
                    entry["storage_tier"],
                    entry["compatibility_status"],
                    entry.get("execution_mode", "simulated_kv_management"),
                    entry.get("last_utility_score", 0.0),
                    entry["scheduling_reason"],
                    entry.get("cold_file_path"),
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to insert KV-cache entry.",
                details=str(exc),
            ) from exc

    return get_cache_entry(db_path, entry["cache_id"])


ALLOWED_CACHE_UPDATE_FIELDS = frozenset(
    {
        "last_accessed_at",
        "access_frequency",
        "recent_access_json",
        "popularity_trend",
        "recomputation_cost_ms",
        "cache_size_bytes",
        "storage_tier",
        "compatibility_status",
        "last_utility_score",
        "scheduling_reason",
        "cold_file_path",
        "token_ids_json",
    }
)


def update_cache_entry(db_path: Path, cache_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    """Update mutable metadata fields for an existing KV-cache entry."""
    get_cache_entry(db_path, cache_id)
    mapped: dict[str, Any] = {}
    for key, value in updates.items():
        col_name = (
            "recent_access_json"
            if key == "recent_access_timestamps"
            else ("token_ids_json" if key == "token_ids" else key)
        )
        if col_name not in ALLOWED_CACHE_UPDATE_FIELDS:
            raise ValueError(f"Disallowed cache entry update field: {col_name}")
        mapped[col_name] = value

    if not mapped:
        return get_cache_entry(db_path, cache_id)

    assignments = ", ".join(f"{col} = ?" for col in mapped.keys())
    params = list(mapped.values()) + [cache_id]

    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                f"UPDATE kv_cache_entries SET {assignments} WHERE cache_id = ?;",
                params,
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to update KV-cache entry.",
                details=str(exc),
            ) from exc

    return get_cache_entry(db_path, cache_id)


def get_cache_entry(db_path: Path, cache_id: str) -> dict[str, Any]:
    """Fetch a single KV-cache entry or raise NotFoundError."""
    with get_db_connection(db_path) as conn:
        try:
            row = conn.execute(
                """
                SELECT k.*, COALESCE(s.name, 'Standalone') AS session_name
                FROM kv_cache_entries k
                LEFT JOIN sessions s ON s.id = k.session_id
                WHERE k.cache_id = ?;
                """,
                (cache_id,),
            ).fetchone()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to read KV-cache entry.", details=str(exc)) from exc

    if row is None:
        raise NotFoundError(
            message=f"KV-cache entry '{cache_id}' was not found.",
            code="cache_entry_not_found",
        )
    return _row_to_cache_entry(row)


def list_cache_entries(
    db_path: Path,
    tier: Optional[str] = None,
    session_id: Optional[str] = None,
    include_evicted: bool = False,
) -> list[dict[str, Any]]:
    """Return KV-cache entries filtered by optional tier or session."""
    clauses: list[str] = []
    params: list[Any] = []

    if not include_evicted:
        clauses.append("k.storage_tier != 'EVICTED'")
    if tier:
        clauses.append("k.storage_tier = ?")
        params.append(tier)
    if session_id:
        clauses.append("k.session_id = ?")
        params.append(session_id)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                f"""
                SELECT k.*, COALESCE(s.name, 'Standalone') AS session_name
                FROM kv_cache_entries k
                LEFT JOIN sessions s ON s.id = k.session_id
                {where_sql}
                ORDER BY
                    CASE k.storage_tier
                        WHEN 'GPU' THEN 1
                        WHEN 'RAM' THEN 2
                        WHEN 'SSD' THEN 3
                        ELSE 4
                    END,
                    k.last_utility_score DESC,
                    k.last_accessed_at DESC;
                """,
                params,
            ).fetchall()
            return [_row_to_cache_entry(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to list KV-cache entries.", details=str(exc)) from exc


def record_cache_event(
    db_path: Path,
    event_type: str,
    algorithm: str,
    reason: str,
    cache_id: Optional[str] = None,
    from_tier: Optional[str] = None,
    to_tier: Optional[str] = None,
    compatibility_result: Optional[str] = None,
) -> dict[str, Any]:
    """Append a scheduling, migration, eviction, or compatibility event log row."""
    event_id = str(uuid.uuid4())
    now_iso = _utc_now_iso()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO cache_events (
                    id, cache_id, event_type, algorithm,
                    from_tier, to_tier, compatibility_result,
                    reason, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    event_id,
                    cache_id,
                    event_type,
                    algorithm,
                    from_tier,
                    to_tier,
                    compatibility_result,
                    reason,
                    now_iso,
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to log cache event.", details=str(exc)) from exc

    return {
        "id": event_id,
        "cache_id": cache_id,
        "event_type": event_type,
        "algorithm": algorithm,
        "from_tier": from_tier,
        "to_tier": to_tier,
        "compatibility_result": compatibility_result,
        "reason": reason,
        "created_at": now_iso,
    }


def list_cache_events(db_path: Path, limit: int = 25) -> list[dict[str, Any]]:
    """Return most recent cache scheduling and compatibility events."""
    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                """
                SELECT
                    id, cache_id, event_type, algorithm,
                    from_tier, to_tier, compatibility_result,
                    reason, created_at
                FROM cache_events
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?;
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to query cache events.", details=str(exc)) from exc


def _row_to_cache_entry(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "cache_id": row["cache_id"],
        "session_id": row["session_id"],
        "session_name": row["session_name"],
        "prompt_id": row["prompt_id"],
        "prompt_preview": row["prompt_preview"],
        "model_id": row["model_id"],
        "model_revision": row["model_revision"],
        "tokenizer_id": row["tokenizer_id"],
        "tokenizer_version": row["tokenizer_version"],
        "token_ids": json.loads(row["token_ids_json"]),
        "token_count": int(row["token_count"]),
        "prefix_hash": row["prefix_hash"],
        "num_layers": int(row["num_layers"]),
        "num_kv_heads": int(row["num_kv_heads"]),
        "head_dim": int(row["head_dim"]),
        "dtype": row["dtype"],
        "kv_layout": row["kv_layout"],
        "position_offset": int(row["position_offset"]),
        "attention_mode": row["attention_mode"],
        "system_prompt_hash": row["system_prompt_hash"],
        "max_seq_len": int(row["max_seq_len"]),
        "created_at": row["created_at"],
        "last_accessed_at": row["last_accessed_at"],
        "access_frequency": int(row["access_frequency"]),
        "recent_access_timestamps": json.loads(row["recent_access_json"]),
        "popularity_trend": float(row["popularity_trend"]),
        "recomputation_cost_ms": float(row["recomputation_cost_ms"]),
        "cache_size_bytes": int(row["cache_size_bytes"]),
        "storage_tier": row["storage_tier"],
        "compatibility_status": row["compatibility_status"],
        "execution_mode": row["execution_mode"],
        "last_utility_score": float(row["last_utility_score"]),
        "scheduling_reason": row["scheduling_reason"],
        "cold_file_path": row["cold_file_path"],
    }
