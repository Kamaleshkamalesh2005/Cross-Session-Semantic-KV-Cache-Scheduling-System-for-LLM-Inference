"""SQLite database management module."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import time
from typing import Any, Iterator

from app.core.exceptions import DatabaseConnectionError


@contextmanager
def get_db_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and ensure it closes cleanly."""
    conn: sqlite3.Connection | None = None
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    except (sqlite3.Error, OSError) as exc:
        raise DatabaseConnectionError(
            message="Failed to connect to SQLite database.",
            details=str(exc),
        ) from exc
    finally:
        if conn is not None:
            conn.close()


def init_db(db_path: Path) -> None:
    """Initialize SQLite WAL mode and core application tables."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS system_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    color TEXT NOT NULL DEFAULT '#3b82f6',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL,
                    model TEXT,
                    latency_ms REAL,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    tokens_per_sec REAL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                ON messages (session_id, created_at);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS semantic_clusters (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    threshold REAL NOT NULL,
                    prompt_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS prompt_embeddings (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    message_id TEXT,
                    prompt_text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    embedding_dim INTEGER NOT NULL,
                    model_name TEXT NOT NULL,
                    cluster_id TEXT,
                    top_match_prompt_id TEXT,
                    top_similarity REAL,
                    is_cache_candidate INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE,
                    FOREIGN KEY (cluster_id) REFERENCES semantic_clusters(id) ON DELETE SET NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_prompt_embeddings_session
                ON prompt_embeddings (session_id, created_at);
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_prompt_embeddings_cluster
                ON prompt_embeddings (cluster_id);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS kv_cache_entries (
                    cache_id TEXT PRIMARY KEY,
                    session_id TEXT,
                    prompt_id TEXT,
                    prompt_preview TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    model_revision TEXT NOT NULL,
                    tokenizer_id TEXT NOT NULL,
                    tokenizer_version TEXT NOT NULL,
                    token_ids_json TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    prefix_hash TEXT NOT NULL,
                    num_layers INTEGER NOT NULL,
                    num_kv_heads INTEGER NOT NULL,
                    head_dim INTEGER NOT NULL,
                    dtype TEXT NOT NULL,
                    kv_layout TEXT NOT NULL,
                    position_offset INTEGER NOT NULL DEFAULT 0,
                    attention_mode TEXT NOT NULL,
                    system_prompt_hash TEXT NOT NULL,
                    max_seq_len INTEGER NOT NULL DEFAULT 8192,
                    created_at TEXT NOT NULL,
                    last_accessed_at TEXT NOT NULL,
                    access_frequency INTEGER NOT NULL DEFAULT 1,
                    recent_access_json TEXT NOT NULL,
                    popularity_trend REAL NOT NULL DEFAULT 0.5,
                    recomputation_cost_ms REAL NOT NULL,
                    cache_size_bytes INTEGER NOT NULL,
                    storage_tier TEXT NOT NULL CHECK(storage_tier IN ('GPU', 'RAM', 'SSD', 'EVICTED')),
                    compatibility_status TEXT NOT NULL,
                    execution_mode TEXT NOT NULL DEFAULT 'simulated_kv_management',
                    last_utility_score REAL NOT NULL DEFAULT 0.0,
                    scheduling_reason TEXT NOT NULL,
                    cold_file_path TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
                    FOREIGN KEY (prompt_id) REFERENCES prompt_embeddings(id) ON DELETE SET NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_kv_cache_tier
                ON kv_cache_entries (storage_tier, last_accessed_at);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_events (
                    id TEXT PRIMARY KEY,
                    cache_id TEXT,
                    event_type TEXT NOT NULL,
                    algorithm TEXT NOT NULL,
                    from_tier TEXT,
                    to_tier TEXT,
                    compatibility_result TEXT,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS benchmark_runs (
                    run_id TEXT PRIMARY KEY,
                    experiment_group_id TEXT NOT NULL,
                    experiment_type TEXT NOT NULL,
                    real_kv_reuse_executed INTEGER NOT NULL DEFAULT 0,
                    algorithm TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    num_prompts INTEGER NOT NULL,
                    num_sessions INTEGER NOT NULL,
                    cache_capacity_mb REAL NOT NULL,
                    seed INTEGER NOT NULL,
                    config_json TEXT NOT NULL,
                    cache_hit_rate_pct REAL NOT NULL,
                    avg_inference_latency_ms REAL NOT NULL,
                    cache_retrieval_overhead_ms REAL NOT NULL,
                    throughput_rps REAL NOT NULL,
                    memory_consumption_bytes INTEGER NOT NULL,
                    eviction_count INTEGER NOT NULL,
                    recomputation_count INTEGER NOT NULL,
                    tier_distribution_json TEXT NOT NULL,
                    notes TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_benchmark_runs_created
                ON benchmark_runs (created_at DESC);
                """
            )
            conn.execute(
                """
                INSERT INTO system_metadata (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at;
                """,
                ("schema_version", "5", now_iso),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                message="Failed to initialize SQLite database schema.",
                details=str(exc),
            ) from exc


def check_db_health(db_path: Path) -> dict[str, Any]:
    """Run a real connectivity check against the SQLite database."""
    start = time.perf_counter()
    with get_db_connection(db_path) as conn:
        try:
            cursor = conn.execute("SELECT 1 AS ok;")
            row = cursor.fetchone()
            if row is None or row["ok"] != 1:
                raise DatabaseConnectionError("SQLite health query returned unexpected result.")

            meta_row = conn.execute(
                "SELECT value FROM system_metadata WHERE key = 'schema_version';"
            ).fetchone()
            schema_version = meta_row["value"] if meta_row is not None else None
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                message="SQLite health check query failed.",
                details=str(exc),
            ) from exc

    latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
    return {
        "status": "connected",
        "database_path": str(db_path),
        "latency_ms": latency_ms,
        "schema_version": schema_version,
    }
