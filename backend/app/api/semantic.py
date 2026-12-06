"""Semantic embedding, cross-session search, and clustering API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.models.semantic import (
    SemanticAnalysisSummary,
    SemanticClustersListResponse,
    SemanticConfigResponse,
    SemanticEmbedRequest,
    SemanticHistoryResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
    SemanticThresholdRequest,
)
from app.services.semantic_service import (
    embed_and_index_prompt,
    get_semantic_clusters,
    get_semantic_config,
    get_semantic_history,
    search_similar_prompts,
    update_semantic_threshold,
)

router = APIRouter(prefix="/semantic", tags=["Semantic Similarity"])


@router.post(
    "/embed",
    response_model=SemanticAnalysisSummary,
    summary="Embed prompt with all-MiniLM-L6-v2, store in SQLite, and find cross-session matches",
)
def post_embed_prompt(
    payload: SemanticEmbedRequest,
    settings: Settings = Depends(get_settings),
) -> SemanticAnalysisSummary:
    """Convert prompt into an embedding, compare with previous prompts, store metadata, and cluster."""
    return embed_and_index_prompt(
        settings=settings,
        prompt=payload.prompt,
        session_id=payload.session_id,
        similarity_threshold=payload.similarity_threshold,
    )


@router.post(
    "/search",
    response_model=SemanticSearchResponse,
    summary="Search top-K semantically similar prompts across sessions",
)
def post_search_similar(
    payload: SemanticSearchRequest,
    settings: Settings = Depends(get_settings),
) -> SemanticSearchResponse:
    """Compute cosine similarity against stored prompt embeddings across all sessions."""
    return search_similar_prompts(
        settings=settings,
        prompt=payload.prompt,
        session_id=payload.session_id,
        top_k=payload.top_k,
        similarity_threshold=payload.similarity_threshold,
    )


@router.get(
    "/clusters",
    response_model=SemanticClustersListResponse,
    summary="List semantic prompt clusters",
)
def get_clusters(
    similarity_threshold: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    settings: Settings = Depends(get_settings),
) -> SemanticClustersListResponse:
    """Return semantic clusters and their member prompts."""
    return get_semantic_clusters(settings=settings, similarity_threshold=similarity_threshold)


@router.get(
    "/history",
    response_model=SemanticHistoryResponse,
    summary="Get stored prompt embedding metadata history",
)
def get_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    settings: Settings = Depends(get_settings),
) -> SemanticHistoryResponse:
    """Return stored prompt embedding metadata without raw binary vectors."""
    return get_semantic_history(settings=settings, session_id=session_id, limit=limit)


@router.get(
    "/config",
    response_model=SemanticConfigResponse,
    summary="Get active semantic engine threshold and model config",
)
def get_config(settings: Settings = Depends(get_settings)) -> SemanticConfigResponse:
    """Return current embedding model and similarity threshold."""
    return get_semantic_config(settings)


@router.put(
    "/config",
    response_model=SemanticConfigResponse,
    summary="Update semantic similarity threshold and recluster stored prompts",
)
def put_config(
    payload: SemanticThresholdRequest,
    settings: Settings = Depends(get_settings),
) -> SemanticConfigResponse:
    """Update the configurable similarity threshold and recompute clusters."""
    return update_semantic_threshold(settings, payload.similarity_threshold)
