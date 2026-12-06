"""SQLite repository for reproducible benchmark runs."""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Optional

from app.core.exceptions import DatabaseConnectionError
from app.database.sqlite import get_db_connection


def save_benchmark_run(db_path: Path, run: dict[str, Any]) -> dict[str, Any]:
    """Persist a completed benchmark result and its exact configuration in SQLite."""
    now_iso = run.get("created_at") or datetime.now(timezone.utc).isoformat()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO benchmark_runs (
                    run_id, experiment_group_id, experiment_type,
                    real_kv_reuse_executed, algorithm, scenario,
                    num_prompts, num_sessions, cache_capacity_mb, seed, config_json,
                    cache_hit_rate_pct, avg_inference_latency_ms,
                    cache_retrieval_overhead_ms, throughput_rps,
                    memory_consumption_bytes, eviction_count,
                    recomputation_count, tier_distribution_json,
                    notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run["run_id"],
                    run["experiment_group_id"],
                    run["experiment_type"],
                    1 if run.get("real_kv_reuse_executed") else 0,
                    run["algorithm"],
                    run["scenario"],
                    run["num_prompts"],
                    run["num_sessions"],
                    run["cache_capacity_mb"],
                    run["seed"],
                    json.dumps(run["config"]),
                    run["cache_hit_rate_pct"],
                    run["avg_inference_latency_ms"],
                    run["cache_retrieval_overhead_ms"],
                    run["throughput_rps"],
                    run["memory_consumption_bytes"],
                    run["eviction_count"],
                    run["recomputation_count"],
                    json.dumps(run["tier_distribution"]),
                    run["notes"],
                    now_iso,
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to save benchmark run.",
                details=str(exc),
            ) from exc

    return {**run, "created_at": now_iso}


def list_benchmark_runs(
    db_path: Path,
    scenario: Optional[str] = None,
    experiment_group_id: Optional[str] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Query saved benchmark runs ordered newest first."""
    clauses: list[str] = []
    params: list[Any] = []
    if scenario:
        clauses.append("scenario = ?")
        params.append(scenario)
    if experiment_group_id:
        clauses.append("experiment_group_id = ?")
        params.append(experiment_group_id)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                f"""
                SELECT *
                FROM benchmark_runs
                {where_sql}
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?;
                """,
                params,
            ).fetchall()
            return [_row_to_benchmark_dict(r) for r in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to query benchmark runs.",
                details=str(exc),
            ) from exc


def clear_benchmark_runs(db_path: Path) -> int:
    """Delete all saved benchmark runs from SQLite."""
    with get_db_connection(db_path) as conn:
        try:
            cursor = conn.execute("DELETE FROM benchmark_runs;")
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to clear benchmark runs.",
                details=str(exc),
            ) from exc


def _row_to_benchmark_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "run_id": row["run_id"],
        "experiment_group_id": row["experiment_group_id"],
        "experiment_type": row["experiment_type"],
        "real_kv_reuse_executed": bool(row["real_kv_reuse_executed"]),
        "algorithm": row["algorithm"],
        "scenario": row["scenario"],
        "num_prompts": int(row["num_prompts"]),
        "num_sessions": int(row["num_sessions"]),
        "cache_capacity_mb": float(row["cache_capacity_mb"]),
        "seed": int(row["seed"]),
        "config": json.loads(row["config_json"]),
        "cache_hit_rate_pct": float(row["cache_hit_rate_pct"]),
        "avg_inference_latency_ms": float(row["avg_inference_latency_ms"]),
        "cache_retrieval_overhead_ms": float(row["cache_retrieval_overhead_ms"]),
        "throughput_rps": float(row["throughput_rps"]),
        "memory_consumption_bytes": int(row["memory_consumption_bytes"]),
        "eviction_count": int(row["eviction_count"]),
        "recomputation_count": int(row["recomputation_count"]),
        "tier_distribution": json.loads(row["tier_distribution_json"]),
        "notes": row["notes"],
        "created_at": row["created_at"],
    }
