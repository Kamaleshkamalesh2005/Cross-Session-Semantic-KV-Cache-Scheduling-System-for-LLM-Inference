"""Pydantic schemas for chat sessions, conversation history, and inference responses."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.models.cache import SchedulingDecisionSummary
from app.models.semantic import SemanticAnalysisSummary


class SessionCreateRequest(BaseModel):
    """Payload for creating a new chat session."""

    name: Optional[str] = Field(default=None, max_length=80)
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class SessionUpdateRequest(BaseModel):
    """Payload for renaming or updating a session's status."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    status: Optional[Literal["active", "archived"]] = None


class SessionResponse(BaseModel):
    """Serialized chat session metadata."""

    id: str
    name: str
    status: str
    color: str
    message_count: int = 0
    last_message_at: Optional[str] = None
    created_at: str
    updated_at: str


class ChatMessageResponse(BaseModel):
    """Serialized message stored in SQLite for a session."""

    id: str
    session_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    model: Optional[str] = None
    latency_ms: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    tokens_per_sec: Optional[float] = None
    created_at: str


class ChatHistoryResponse(BaseModel):
    """Conversation history for a single session."""

    session: SessionResponse
    messages: List[ChatMessageResponse]


class ChatRequest(BaseModel):
    """Incoming prompt sent to the LLM for a specific session."""

    session_id: Optional[str] = Field(
        default=None,
        description="Existing session ID. If omitted, a new session is created automatically.",
    )
    prompt: str = Field(..., min_length=1, max_length=16000)


class ProcessingStep(BaseModel):
    """Real execution step recorded while fulfilling a chat request."""

    label: str
    status: Literal["completed", "failed"]
    detail: Optional[str] = None


class ChatResponse(BaseModel):
    """Response returned by POST /api/chat with real Ollama telemetry."""

    session: SessionResponse
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    processing_steps: List[ProcessingStep]
    semantic_analysis: Optional[SemanticAnalysisSummary] = None
    scheduling_decision: Optional[SchedulingDecisionSummary] = None


class ClearHistoryResponse(BaseModel):
    """Result of clearing all messages in a session."""

    session_id: str
    deleted_messages: int


class RecentTurnMetric(BaseModel):
    """Single assistant generation timing record."""

    id: str
    session_id: str
    session_name: str
    model: Optional[str] = None
    latency_ms: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    tokens_per_sec: Optional[float] = None
    created_at: str


class InferenceMetricsResponse(BaseModel):
    """Aggregate real inference metrics queried from SQLite."""

    total_sessions: int
    total_messages: int
    assistant_turns: int
    avg_latency_ms: Optional[float] = None
    avg_tokens_per_sec: Optional[float] = None
    total_prompt_tokens: int
    total_completion_tokens: int
    recent_turns: List[RecentTurnMetric]
