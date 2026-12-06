"""Semantic prompt clustering service using Scikit-learn AgglomerativeClustering."""

from pathlib import Path
from typing import Any

import numpy as np
from sklearn.cluster import AgglomerativeClustering

from app.database.semantic_repository import (
    list_all_embeddings,
    list_clusters_with_members,
    replace_clusters_and_assignments,
)
from app.services.embedding_service import deserialize_embedding


def recompute_clusters(db_path: Path, similarity_threshold: float) -> list[dict[str, Any]]:
    """Group all stored prompt embeddings into semantic clusters and persist to SQLite."""
    records = list_all_embeddings(db_path, include_blob=True)
    if not records:
        replace_clusters_and_assignments(db_path, [], {})
        return []

    if len(records) == 1:
        only = records[0]
        clusters = [
            {
                "id": "cluster-1",
                "label": only["prompt"][:80],
                "threshold": similarity_threshold,
                "prompt_count": 1,
            }
        ]
        replace_clusters_and_assignments(db_path, clusters, {only["id"]: "cluster-1"})
        return list_clusters_with_members(db_path)

    matrix = np.vstack(
        [deserialize_embedding(r["embedding"], r["embedding_dim"]) for r in records]
    )
    distance_threshold = max(0.01, min(0.99, 1.0 - float(similarity_threshold)))

    clustering = AgglomerativeClustering(
        n_clusters=None,
        metric="cosine",
        linkage="average",
        distance_threshold=distance_threshold,
    )
    raw_labels = clustering.fit_predict(matrix)

    # Group indices by raw label in deterministic order of first appearance
    grouped_indices: dict[int, list[int]] = {}
    for idx, raw_label in enumerate(raw_labels):
        grouped_indices.setdefault(int(raw_label), []).append(idx)

    clusters_to_save: list[dict[str, Any]] = []
    prompt_to_cluster: dict[str, str] = {}

    for cluster_num, (_raw_label, member_indices) in enumerate(grouped_indices.items(), start=1):
        cluster_id = f"cluster-{cluster_num}"
        sub_matrix = matrix[member_indices]
        centroid = sub_matrix.mean(axis=0)
        norm = np.linalg.norm(centroid)
        if norm > 0:
            centroid = centroid / norm
        # Pick the member prompt closest to the cluster centroid as its representative label
        sims = sub_matrix @ centroid
        rep_idx = member_indices[int(np.argmax(sims))]
        rep_prompt = records[rep_idx]["prompt"]
        label = rep_prompt[:77] + "..." if len(rep_prompt) > 80 else rep_prompt

        clusters_to_save.append(
            {
                "id": cluster_id,
                "label": label,
                "threshold": similarity_threshold,
                "prompt_count": len(member_indices),
            }
        )
        for m_idx in member_indices:
            prompt_to_cluster[records[m_idx]["id"]] = cluster_id

    replace_clusters_and_assignments(db_path, clusters_to_save, prompt_to_cluster)
    return list_clusters_with_members(db_path)
