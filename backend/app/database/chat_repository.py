"""SQLite repository functions for chat sessions and conversation messages."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any, Optional
import uuid

from app.core.exceptions import DatabaseConnectionError, NotFoundError
from app.database.sqlite import get_db_connection

SESSION_COLORS = [
    "#3b82f6",  # blue
    "#10b981",  # emerald
    "#f59e0b",  # amber
    "#8b5cf6",  # purple
    "#ec4899",  # pink
    "#06b6d4",  # cyan
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_session_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "status": row["status"],
        "color": row["color"],
        "message_count": row["message_count"],
        "last_message_at": row["last_message_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_message_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "role": row["role"],
        "content": row["content"],
        "model": row["model"],
        "latency_ms": row["latency_ms"],
        "prompt_tokens": row["prompt_tokens"],
        "completion_tokens": row["completion_tokens"],
        "tokens_per_sec": row["tokens_per_sec"],
        "created_at": row["created_at"],
    }


def list_sessions(db_path: Path) -> list[dict[str, Any]]:
    """Return all sessions ordered by most recently updated, with message counts."""
    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                """
                SELECT
                    s.id,
                    s.name,
                    s.status,
                    s.color,
                    s.created_at,
                    s.updated_at,
                    COUNT(m.id) AS message_count,
                    MAX(m.created_at) AS last_message_at
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC, s.created_at DESC;
                """
            ).fetchall()
            return [_row_to_session_dict(row) for row in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to list chat sessions.", details=str(exc)) from exc


def get_session(db_path: Path, session_id: str) -> dict[str, Any]:
    """Return a single session or raise NotFoundError."""
    with get_db_connection(db_path) as conn:
        try:
            row = conn.execute(
                """
                SELECT
                    s.id,
                    s.name,
                    s.status,
                    s.color,
                    s.created_at,
                    s.updated_at,
                    COUNT(m.id) AS message_count,
                    MAX(m.created_at) AS last_message_at
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                WHERE s.id = ?
                GROUP BY s.id;
                """,
                (session_id,),
            ).fetchone()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to load chat session.", details=str(exc)) from exc

    if row is None:
        raise NotFoundError(
            message=f"Session '{session_id}' was not found.",
            code="session_not_found",
        )
    return _row_to_session_dict(row)


def create_session(
    db_path: Path,
    name: Optional[str] = None,
    color: Optional[str] = None,
) -> dict[str, Any]:
    """Create and persist a new chat session."""
    now_iso = _utc_now_iso()
    session_id = str(uuid.uuid4())

    with get_db_connection(db_path) as conn:
        try:
            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM sessions;").fetchone()
            existing_count = int(count_row["cnt"]) if count_row is not None else 0
            resolved_name = (name or "").strip() or f"Session {chr(65 + (existing_count % 26))}" if existing_count < 26 and not (name or "").strip() else (name or "").strip() or f"Session {existing_count + 1}"
            resolved_color = color or SESSION_COLORS[existing_count % len(SESSION_COLORS)]

            conn.execute(
                """
                INSERT INTO sessions (id, name, status, color, created_at, updated_at)
                VALUES (?, ?, 'active', ?, ?, ?);
                """,
                (session_id, resolved_name, resolved_color, now_iso, now_iso),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to create chat session.", details=str(exc)) from exc

    return get_session(db_path, session_id)


def update_session(
    db_path: Path,
    session_id: str,
    name: Optional[str] = None,
    status: Optional[str] = None,
) -> dict[str, Any]:
    """Rename or update status of an existing chat session."""
    existing = get_session(db_path, session_id)
    new_name = name.strip() if name is not None and name.strip() else existing["name"]
    new_status = status if status is not None else existing["status"]
    now_iso = _utc_now_iso()

    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                UPDATE sessions
                SET name = ?, status = ?, updated_at = ?
                WHERE id = ?;
                """,
                (new_name, new_status, now_iso, session_id),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to update chat session.", details=str(exc)) from exc

    return get_session(db_path, session_id)


def delete_session(db_path: Path, session_id: str) -> None:
    """Delete a session and all its associated messages."""
    get_session(db_path, session_id)
    with get_db_connection(db_path) as conn:
        try:
            conn.execute("DELETE FROM sessions WHERE id = ?;", (session_id,))
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to delete chat session.", details=str(exc)) from exc


def get_session_messages(db_path: Path, session_id: str) -> list[dict[str, Any]]:
    """Return all messages in chronological order for a session."""
    get_session(db_path, session_id)
    with get_db_connection(db_path) as conn:
        try:
            rows = conn.execute(
                """
                SELECT
                    id, session_id, role, content, model,
                    latency_ms, prompt_tokens, completion_tokens,
                    tokens_per_sec, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY created_at ASC, rowid ASC;
                """,
                (session_id,),
            ).fetchall()
            return [_row_to_message_dict(row) for row in rows]
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to load conversation history.", details=str(exc)) from exc


def save_chat_turn(
    db_path: Path,
    session_id: str,
    user_content: str,
    assistant_content: str,
    model: str,
    latency_ms: float,
    prompt_tokens: Optional[int],
    completion_tokens: Optional[int],
    tokens_per_sec: Optional[float],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Persist a user prompt and assistant reply atomically for a session."""
    get_session(db_path, session_id)
    user_id = str(uuid.uuid4())
    assistant_id = str(uuid.uuid4())
    user_ts = _utc_now_iso()
    assistant_ts = _utc_now_iso()
    if assistant_ts <= user_ts:
        assistant_ts = datetime.now(timezone.utc).isoformat()

    with get_db_connection(db_path) as conn:
        try:
            conn.execute(
                """
                INSERT INTO messages (
                    id, session_id, role, content, model,
                    latency_ms, prompt_tokens, completion_tokens,
                    tokens_per_sec, created_at
                )
                VALUES (?, ?, 'user', ?, NULL, NULL, NULL, NULL, NULL, ?);
                """,
                (user_id, session_id, user_content, user_ts),
            )
            conn.execute(
                """
                INSERT INTO messages (
                    id, session_id, role, content, model,
                    latency_ms, prompt_tokens, completion_tokens,
                    tokens_per_sec, created_at
                )
                VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    assistant_id,
                    session_id,
                    assistant_content,
                    model,
                    latency_ms,
                    prompt_tokens,
                    completion_tokens,
                    tokens_per_sec,
                    assistant_ts,
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?;",
                (assistant_ts, session_id),
            )
            conn.commit()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to save chat messages.", details=str(exc)) from exc

    messages = get_session_messages(db_path, session_id)
    by_id = {m["id"]: m for m in messages}
    return by_id[user_id], by_id[assistant_id]


def clear_session_messages(db_path: Path, session_id: str) -> int:
    """Delete all messages inside a session while keeping the session itself."""
    get_session(db_path, session_id)
    now_iso = _utc_now_iso()
    with get_db_connection(db_path) as conn:
        try:
            cursor = conn.execute("DELETE FROM messages WHERE session_id = ?;", (session_id,))
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?;", (now_iso, session_id))
            conn.commit()
            return cursor.rowcount
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to clear conversation history.", details=str(exc)) from exc


def get_inference_metrics(db_path: Path) -> dict[str, Any]:
    """Compute real aggregate metrics from stored sessions and assistant messages."""
    with get_db_connection(db_path) as conn:
        try:
            session_count = int(
                conn.execute("SELECT COUNT(*) AS c FROM sessions;").fetchone()["c"]
            )
            message_count = int(
                conn.execute("SELECT COUNT(*) AS c FROM messages;").fetchone()["c"]
            )
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) AS assistant_turns,
                    AVG(latency_ms) AS avg_latency_ms,
                    AVG(tokens_per_sec) AS avg_tokens_per_sec,
                    SUM(COALESCE(prompt_tokens, 0)) AS total_prompt_tokens,
                    SUM(COALESCE(completion_tokens, 0)) AS total_completion_tokens
                FROM messages
                WHERE role = 'assistant';
                """
            ).fetchone()
            recent_rows = conn.execute(
                """
                SELECT
                    m.id,
                    m.session_id,
                    s.name AS session_name,
                    m.model,
                    m.latency_ms,
                    m.prompt_tokens,
                    m.completion_tokens,
                    m.tokens_per_sec,
                    m.created_at
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE m.role = 'assistant'
                ORDER BY m.created_at DESC, m.rowid DESC
                LIMIT 20;
                """
            ).fetchall()
        except sqlite3.Error as exc:
            raise DatabaseConnectionError("Failed to query inference metrics.", details=str(exc)) from exc

    recent = [
        {
            "id": r["id"],
            "session_id": r["session_id"],
            "session_name": r["session_name"],
            "model": r["model"],
            "latency_ms": r["latency_ms"],
            "prompt_tokens": r["prompt_tokens"],
            "completion_tokens": r["completion_tokens"],
            "tokens_per_sec": r["tokens_per_sec"],
            "created_at": r["created_at"],
        }
        for r in reversed(recent_rows)
    ]

    return {
        "total_sessions": session_count,
        "total_messages": message_count,
        "assistant_turns": int(agg["assistant_turns"] or 0),
        "avg_latency_ms": round(float(agg["avg_latency_ms"]), 2) if agg["avg_latency_ms"] is not None else None,
        "avg_tokens_per_sec": round(float(agg["avg_tokens_per_sec"]), 2) if agg["avg_tokens_per_sec"] is not None else None,
        "total_prompt_tokens": int(agg["total_prompt_tokens"] or 0),
        "total_completion_tokens": int(agg["total_completion_tokens"] or 0),
        "recent_turns": recent,
    }
