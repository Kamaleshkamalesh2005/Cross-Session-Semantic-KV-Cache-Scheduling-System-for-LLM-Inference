"""High-level semantic engine orchestration service."""

from typing import Optional

from app.core.config import Settings
from app.database.chat_repository import get_session
from app.database.semantic_repository import (
    get_configured_threshold,
    get_prompt_embedding,
    list_all_embeddings,
    list_clusters_with_members,
    list_embedding_history,
    save_prompt_embedding,
    set_configured_threshold,
)
from app.models.semantic import (
    CANDIDATE_NOTICE,
    SemanticAnalysisSummary,
    SemanticClusterResponse,
    SemanticClustersListResponse,
    SemanticConfigResponse,
    SemanticHistoryItem,
    SemanticHistoryResponse,
    SemanticSearchResponse,
    SimilarPromptMatch,
)
from app.services.clustering_service import recompute_clusters
from app.services.embedding_service import generate_embedding, serialize_embedding
from app.services.similarity_service import find_similar_prompts


def resolve_threshold(settings: Settings, override: Optional[float] = None) -> float:
    """Resolve active similarity threshold from request override or persisted setting."""
    if override is not None:
        return float(override)
    return get_configured_threshold(
        settings.resolved_database_path,
        settings.SEMANTIC_SIMILARITY_THRESHOLD,
    )


def get_semantic_config(settings: Settings) -> SemanticConfigResponse:
    """Return active semantic model, threshold, and top-K settings."""
    return SemanticConfigResponse(
        embedding_model=settings.EMBEDDING_MODEL,
        similarity_threshold=resolve_threshold(settings),
        top_k=settings.SEMANTIC_TOP_K,
    )


def update_semantic_threshold(
    settings: Settings,
    similarity_threshold: float,
) -> SemanticConfigResponse:
    """Persist new similarity threshold and recompute semantic clusters."""
    db_path = settings.resolved_database_path
    saved = set_configured_threshold(db_path, similarity_threshold)
    recompute_clusters(db_path, saved)
    return SemanticConfigResponse(
        embedding_model=settings.EMBEDDING_MODEL,
        similarity_threshold=saved,
        top_k=settings.SEMANTIC_TOP_K,
    )


def embed_and_index_prompt(
    settings: Settings,
    prompt: str,
    session_id: Optional[str] = None,
    message_id: Optional[str] = None,
    similarity_threshold: Optional[float] = None,
) -> SemanticAnalysisSummary:
    """Embed a prompt, find cross-session matches, store in SQLite, and recluster."""
    db_path = settings.resolved_database_path
    if session_id is not None:
        get_session(db_path, session_id)

    threshold = resolve_threshold(settings, similarity_threshold)
    vector = generate_embedding(prompt, settings.EMBEDDING_MODEL)
    existing_records = list_all_embeddings(db_path, include_blob=True)

    raw_matches = find_similar_prompts(
        query_embedding=vector,
        stored_records=existing_records,
        threshold=threshold,
        top_k=settings.SEMANTIC_TOP_K,
        current_session_id=session_id,
    )

    top_match = raw_matches[0] if raw_matches else None
    has_candidate = any(m["meets_threshold"] for m in raw_matches)

    stored = save_prompt_embedding(
        db_path=db_path,
        prompt_text=prompt.strip(),
        embedding_bytes=serialize_embedding(vector),
        embedding_dim=int(vector.shape[0]),
        model_name=settings.EMBEDDING_MODEL,
        session_id=session_id,
        message_id=message_id,
        top_match_prompt_id=top_match["prompt_id"] if top_match else None,
        top_similarity=top_match["similarity"] if top_match else None,
        is_cache_candidate=has_candidate,
    )

    recompute_clusters(db_path, threshold)
    refreshed = get_prompt_embedding(db_path, stored["id"])

    return SemanticAnalysisSummary(
        prompt_id=refreshed["id"],
        incoming_prompt=refreshed["prompt"],
        session_id=refreshed["session_id"],
        cluster_id=refreshed["cluster_id"],
        embedding_model=settings.EMBEDDING_MODEL,
        embedding_dim=int(vector.shape[0]),
        similarity_threshold=threshold,
        has_cache_candidate=has_candidate,
        kv_cache_compatible=False,
        candidate_notice=CANDIDATE_NOTICE,
        top_matches=[SimilarPromptMatch(**m) for m in raw_matches],
    )


def search_similar_prompts(
    settings: Settings,
    prompt: str,
    session_id: Optional[str] = None,
    top_k: Optional[int] = None,
    similarity_threshold: Optional[float] = None,
) -> SemanticSearchResponse:
    """Compare an incoming prompt against stored embeddings without persisting it."""
    db_path = settings.resolved_database_path
    threshold = resolve_threshold(settings, similarity_threshold)
    resolved_top_k = top_k or settings.SEMANTIC_TOP_K

    vector = generate_embedding(prompt, settings.EMBEDDING_MODEL)
    stored_records = list_all_embeddings(db_path, include_blob=True)

    raw_matches = find_similar_prompts(
        query_embedding=vector,
        stored_records=stored_records,
        threshold=threshold,
        top_k=resolved_top_k,
        current_session_id=session_id,
    )
    has_candidate = any(m["meets_threshold"] for m in raw_matches)

    return SemanticSearchResponse(
        incoming_prompt=prompt.strip(),
        session_id=session_id,
        embedding_model=settings.EMBEDDING_MODEL,
        embedding_dim=int(vector.shape[0]),
        similarity_threshold=threshold,
        total_indexed_prompts=len(stored_records),
        has_cache_candidate=has_candidate,
        kv_cache_compatible=False,
        candidate_notice=CANDIDATE_NOTICE,
        matches=[SimilarPromptMatch(**m) for m in raw_matches],
    )


def get_semantic_clusters(
    settings: Settings,
    similarity_threshold: Optional[float] = None,
) -> SemanticClustersListResponse:
    """Return semantic clusters, optionally recomputing if threshold override is passed."""
    db_path = settings.resolved_database_path
    threshold = resolve_threshold(settings, similarity_threshold)
    if similarity_threshold is not None:
        clusters = recompute_clusters(db_path, threshold)
    else:
        clusters = list_clusters_with_members(db_path)

    return SemanticClustersListResponse(
        similarity_threshold=threshold,
        total_clusters=len(clusters),
        clusters=[SemanticClusterResponse(**c) for c in clusters],
    )


def get_semantic_history(
    settings: Settings,
    session_id: Optional[str] = None,
    limit: int = 50,
) -> SemanticHistoryResponse:
    """Return stored prompt embedding metadata records."""
    db_path = settings.resolved_database_path
    threshold = resolve_threshold(settings)
    records = list_embedding_history(db_path, session_id=session_id, limit=limit)

    return SemanticHistoryResponse(
        similarity_threshold=threshold,
        total_records=len(records),
        items=[SemanticHistoryItem(**rec) for rec in records],
    )
