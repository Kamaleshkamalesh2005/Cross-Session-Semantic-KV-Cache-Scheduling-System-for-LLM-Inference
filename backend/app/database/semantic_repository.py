"""SQLite repository for prompt embeddings, semantic clusters, and threshold config."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any, Optional
import uuid

from app.core.exceptions import DatabaseConnectionError
from app.database.sqlite import get_db_connection


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_configured_threshold(db_path: Path, default_threshold: float) -> float:
    """Read persisted similarity threshold from system_metadata or return default."""
    with get_db_connection(db_path) as conn:
        try:
            row = conn.execute(
                "SELECT value FROM system_metadata WHERE key = 'semantic_similarity_threshold';"
            ).fetchone()
            if row is not None:
                return float(row["value"])
        except (sqlite3.Error, ValueError):
            pass
    return default_threshold


def set_configured_threshold(db_path: Path, threshold: float) -> float:
    """Persist similarity threshold into system_metadata."""
    now_iso = _utc_now_iso()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO system_metadata (key, value, updated_at)
                VALUES ('semantic_similarity_threshold', ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at;
                """,
                (f"{threshold:.4f}", now_iso),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to persist semantic similarity threshold.",
                details=str(exc),
            ) from exc
    return threshold


def save_prompt_embedding(
    db_path: Path,
    prompt_text: str,
    embedding_bytes: bytes,
    embedding_dim: int,
    model_name: str,
    session_id: Optional[str] = None,
    message_id: Optional[str] = None,
    top_match_prompt_id: Optional[str] = None,
    top_similarity: Optional[float] = None,
    is_cache_candidate: bool = False,
) -> dict[str, Any]:
    """Insert a prompt embedding record into SQLite and return its metadata."""
    prompt_id = str(uuid.uuid4())
    now_iso = _utc_now_iso()

    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO prompt_embeddings (
                    id, session_id, message_id, prompt_text,
                    embedding, embedding_dim, model_name,
                    cluster_id, top_match_prompt_id, top_similarity,
                    is_cache_candidate, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?);
                """,
                (
                    prompt_id,
                    session_id,
                    message_id,
                    prompt_text,
                    sqlite3.Binary(embedding_bytes),
                    embedding_dim,
                    model_name,
                    top_match_prompt_id,
                    top_similarity,
                    1 if is_cache_candidate else 0,
                    now_iso,
                ),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to store prompt embedding.",
                details=str(exc),
            ) from exc

    return get_prompt_embedding(db_path, prompt_id)


def get_prompt_embedding(db_path: Path, prompt_id: str) -> dict[str, Any]:
    """Fetch a single prompt embedding metadata row by ID."""
    with get_db_connection(db_path) as conn:
        try:
            row = conn.execute(
                """
                SELECT
                    pe.id,
                    pe.session_id,
                    COALESCE(s.name, 'Standalone') AS session_name,
                    pe.message_id,
                    pe.prompt_text,
                    pe.embedding,
                    pe.embedding_dim,
                    pe.model_name,
                    pe.cluster_id,
                    pe.top_match_prompt_id,
                    pe.top_similarity,
                    pe.is_cache_candidate,
                    pe.created_at
                FROM prompt_embeddings pe
                LEFT JOIN sessions s ON s.id = pe.session_id
                WHERE pe.id = ?;
                """,
                (prompt_id,),
            ).fetchone()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to fetch prompt embedding.", details=str(exc)) from exc

    if row is None:
        raise DatabaseConnectionError(f"Prompt embedding '{prompt_id}' not found after insert.")

    return _row_to_embedding_record(row, include_blob=True)


def list_all_embeddings(db_path: Path, include_blob: bool = True) -> list[dict[str, Any]]:
    """Fetch all stored prompt embeddings ordered chronologically."""
    columns = (
        "pe.id, pe.session_id, COALESCE(s.name, 'Standalone') AS session_name, "
        "pe.message_id, pe.prompt_text, "
        + ("pe.embedding, " if include_blob else "")
        + "pe.embedding_dim, pe.model_name, pe.cluster_id, "
        "pe.top_match_prompt_id, pe.top_similarity, pe.is_cache_candidate, pe.created_at"
    )
    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                f"""
                SELECT {columns}
                FROM prompt_embeddings pe
                LEFT JOIN sessions s ON s.id = pe.session_id
                ORDER BY pe.created_at ASC, pe.rowid ASC;
                """
            ).fetchall()
            return [_row_to_embedding_record(row, include_blob=include_blob) for row in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to load prompt embeddings.", details=str(exc)) from exc


def list_embedding_history(
    db_path: Path,
    session_id: Optional[str] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Fetch recent prompt embedding metadata records without raw binary blobs."""
    with get_db_connection(db_path) as conn:
        try:
            if session_id:
                rows = conn.execute(
                    """
                    SELECT
                        pe.id, pe.session_id, COALESCE(s.name, 'Standalone') AS session_name,
                        pe.message_id, pe.prompt_text, pe.embedding_dim, pe.model_name,
                        pe.cluster_id, pe.top_match_prompt_id, pe.top_similarity,
                        pe.is_cache_candidate, pe.created_at
                    FROM prompt_embeddings pe
                    LEFT JOIN sessions s ON s.id = pe.session_id
                    WHERE pe.session_id = ?
                    ORDER BY pe.created_at DESC, pe.rowid DESC
                    LIMIT ?;
                    """,
                    (session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        pe.id, pe.session_id, COALESCE(s.name, 'Standalone') AS session_name,
                        pe.message_id, pe.prompt_text, pe.embedding_dim, pe.model_name,
                        pe.cluster_id, pe.top_match_prompt_id, pe.top_similarity,
                        pe.is_cache_candidate, pe.created_at
                    FROM prompt_embeddings pe
                    LEFT JOIN sessions s ON s.id = pe.session_id
                    ORDER BY pe.created_at DESC, pe.rowid DESC
                    LIMIT ?;
                    """,
                    (limit,),
                ).fetchall()
            return [_row_to_embedding_record(row, include_blob=False) for row in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to load semantic history.", details=str(exc)) from exc


def replace_clusters_and_assignments(
    db_path: Path,
    clusters: list[dict[str, Any]],
    prompt_to_cluster: dict[str, str],
) -> None:
    """Persist updated semantic clusters and assign cluster_id on prompt_embeddings."""
    now_iso = _utc_now_iso()
    with get_db_connection(db_path) as conn:
        try:
            conn.execute("UPDATE prompt_embeddings SET cluster_id = NULL;")
            conn.execute("DELETE FROM semantic_clusters;")

            for cluster in clusters:
                conn.execute(
                    """
                    INSERT INTO semantic_clusters (id, label, threshold, prompt_count, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        cluster["id"],
                        cluster["label"],
                        cluster["threshold"],
                        cluster["prompt_count"],
                        now_iso,
                        now_iso,
                    ),
                )

            for prompt_id, cluster_id in prompt_to_cluster.items():
                conn.execute(
                    "UPDATE prompt_embeddings SET cluster_id = ? WHERE id = ?;",
                    (cluster_id, prompt_id),
                )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError(
                "Failed to persist semantic clusters.",
                details=str(exc),
            ) from exc


def list_clusters_with_members(db_path: Path) -> list[dict[str, Any]]:
    """Return all semantic clusters along with their member prompts."""
    with get_db_connection(db_path) as conn:
        try:
            cluster_rows = conn.execute(
                """
                SELECT id, label, threshold, prompt_count, created_at, updated_at
                FROM semantic_clusters
                ORDER BY prompt_count DESC, id ASC;
                """
            ).fetchall()

            member_rows = conn.execute(
                """
                SELECT
                    pe.id, pe.session_id, COALESCE(s.name, 'Standalone') AS session_name,
                    pe.prompt_text, pe.cluster_id, pe.top_similarity,
                    pe.is_cache_candidate, pe.created_at
                FROM prompt_embeddings pe
                LEFT JOIN sessions s ON s.id = pe.session_id
                WHERE pe.cluster_id IS NOT NULL
                ORDER BY pe.created_at ASC, pe.rowid ASC;
                """
            ).fetchall()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to query semantic clusters.", details=str(exc)) from exc

    members_by_cluster: dict[str, list[dict[str, Any]]] = {}
    for row in member_rows:
        cid = row["cluster_id"]
        members_by_cluster.setdefault(cid, []).append(
            {
                "prompt_id": row["id"],
                "session_id": row["session_id"],
                "session_name": row["session_name"],
                "prompt": row["prompt_text"],
                "top_similarity": row["top_similarity"],
                "is_cache_candidate": bool(row["is_cache_candidate"]),
                "created_at": row["created_at"],
            }
        )

    result: list[dict[str, Any]] = []
    for c_row in cluster_rows:
        cid = c_row["id"]
        members = members_by_cluster.get(cid, [])
        result.append(
            {
                "cluster_id": cid,
                "label": c_row["label"],
                "threshold": c_row["threshold"],
                "prompt_count": len(members),
                "members": members,
                "created_at": c_row["created_at"],
                "updated_at": c_row["updated_at"],
            }
        )
    return result


def _row_to_embedding_record(row: sqlite3.Row, include_blob: bool) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": row["id"],
        "session_id": row["session_id"],
        "session_name": row["session_name"],
        "message_id": row["message_id"],
        "prompt": row["prompt_text"],
        "embedding_dim": row["embedding_dim"],
        "model_name": row["model_name"],
        "cluster_id": row["cluster_id"],
        "top_match_prompt_id": row["top_match_prompt_id"],
        "top_similarity": row["top_similarity"],
        "is_cache_candidate": bool(row["is_cache_candidate"]),
        "created_at": row["created_at"],
    }
    if include_blob:
        record["embedding"] = row["embedding"]
    return record
