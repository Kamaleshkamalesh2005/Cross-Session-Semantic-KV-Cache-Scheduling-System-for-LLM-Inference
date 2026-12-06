"""Pydantic schemas for Phase 3 semantic embedding, search, and clustering."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

CANDIDATE_NOTICE = (
    "Semantic similarity identifies possible cache candidates only. "
    "KV-cache compatibility is not automatically declared."
)


class SemanticEmbedRequest(BaseModel):
    """Request payload for POST /api/semantic/embed."""

    prompt: str = Field(..., min_length=1, max_length=16000)
    session_id: Optional[str] = None
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class SemanticSearchRequest(BaseModel):
    """Request payload for POST /api/semantic/search."""

    prompt: str = Field(..., min_length=1, max_length=16000)
    session_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class SemanticThresholdRequest(BaseModel):
    """Request payload for updating the global semantic similarity threshold."""

    similarity_threshold: float = Field(..., ge=0.0, le=1.0)


class SimilarPromptMatch(BaseModel):
    """Single top-K semantic match returned from cross-session comparison."""

    prompt_id: str
    prompt: str
    session_id: Optional[str] = None
    session_name: str
    cluster_id: Optional[str] = None
    similarity: float
    similarity_percentage: float
    is_cross_session: bool
    meets_threshold: bool
    compatibility_status: Literal["candidate_unverified", "below_threshold"]
    kv_cache_compatible: bool = False
    created_at: str


class SemanticAnalysisSummary(BaseModel):
    """Compact semantic matching result attached to chat turns and embed responses."""

    prompt_id: Optional[str] = None
    incoming_prompt: str
    session_id: Optional[str] = None
    cluster_id: Optional[str] = None
    embedding_model: str
    embedding_dim: int
    similarity_threshold: float
    has_cache_candidate: bool
    kv_cache_compatible: bool = False
    candidate_notice: str = CANDIDATE_NOTICE
    top_matches: List[SimilarPromptMatch]


class SemanticSearchResponse(BaseModel):
    """Response payload for POST /api/semantic/search."""

    incoming_prompt: str
    session_id: Optional[str] = None
    embedding_model: str
    embedding_dim: int
    similarity_threshold: float
    total_indexed_prompts: int
    has_cache_candidate: bool
    kv_cache_compatible: bool = False
    candidate_notice: str = CANDIDATE_NOTICE
    matches: List[SimilarPromptMatch]


class ClusterMember(BaseModel):
    """Prompt metadata belonging to a semantic cluster."""

    prompt_id: str
    session_id: Optional[str] = None
    session_name: str
    prompt: str
    top_similarity: Optional[float] = None
    is_cache_candidate: bool
    created_at: str


class SemanticClusterResponse(BaseModel):
    """Cluster summary with member prompts."""

    cluster_id: str
    label: str
    threshold: float
    prompt_count: int
    members: List[ClusterMember]
    created_at: str
    updated_at: str


class SemanticClustersListResponse(BaseModel):
    """Response payload for GET /api/semantic/clusters."""

    similarity_threshold: float
    total_clusters: int
    clusters: List[SemanticClusterResponse]


class SemanticHistoryItem(BaseModel):
    """Stored prompt embedding metadata record."""

    id: str
    session_id: Optional[str] = None
    session_name: str
    message_id: Optional[str] = None
    prompt: str
    embedding_dim: int
    model_name: str
    cluster_id: Optional[str] = None
    top_match_prompt_id: Optional[str] = None
    top_similarity: Optional[float] = None
    is_cache_candidate: bool
    created_at: str


class SemanticHistoryResponse(BaseModel):
    """Response payload for GET /api/semantic/history."""

    similarity_threshold: float
    total_records: int
    items: List[SemanticHistoryItem]


class SemanticConfigResponse(BaseModel):
    """Current semantic engine configuration."""

    embedding_model: str
    similarity_threshold: float
    top_k: int
