"""Cosine similarity search service across stored prompt embeddings."""

from typing import Any, Optional

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.services.embedding_service import deserialize_embedding


def find_similar_prompts(
    query_embedding: np.ndarray,
    stored_records: list[dict[str, Any]],
    threshold: float,
    top_k: int = 5,
    current_session_id: Optional[str] = None,
    exclude_prompt_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Compare query embedding with stored embeddings and return top-K matches."""
    candidates = [
        rec for rec in stored_records
        if exclude_prompt_id is None or rec["id"] != exclude_prompt_id
    ]
    if not candidates:
        return []

    matrix = np.vstack(
        [
            deserialize_embedding(rec["embedding"], rec["embedding_dim"])
            for rec in candidates
        ]
    )
    query_2d = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
    scores = cosine_similarity(query_2d, matrix)[0]

    ranked_indices = np.argsort(scores)[::-1][:top_k]
    matches: list[dict[str, Any]] = []

    for idx in ranked_indices:
        rec = candidates[int(idx)]
        raw_score = float(np.clip(scores[int(idx)], -1.0, 1.0))
        similarity = round(raw_score, 4)
        similarity_pct = round(max(0.0, raw_score) * 100.0, 2)
        meets_threshold = raw_score >= threshold
        is_cross_session = bool(
            current_session_id is not None
            and rec["session_id"] is not None
            and rec["session_id"] != current_session_id
        )

        matches.append(
            {
                "prompt_id": rec["id"],
                "prompt": rec["prompt"],
                "session_id": rec["session_id"],
                "session_name": rec["session_name"],
                "cluster_id": rec["cluster_id"],
                "similarity": similarity,
                "similarity_percentage": similarity_pct,
                "is_cross_session": is_cross_session,
                "meets_threshold": meets_threshold,
                "compatibility_status": (
                    "candidate_unverified" if meets_threshold else "below_threshold"
                ),
                "kv_cache_compatible": False,
                "created_at": rec["created_at"],
            }
        )

    return matches
