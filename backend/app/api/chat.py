"""Chat and session management API endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.models.chat import (
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    ClearHistoryResponse,
    InferenceMetricsResponse,
    SessionCreateRequest,
    SessionResponse,
    SessionUpdateRequest,
)
from app.services.chat_service import (
    clear_chat_history,
    create_chat_session,
    delete_chat_session,
    get_chat_history,
    get_chat_metrics,
    list_chat_sessions,
    process_chat_turn,
    update_chat_session,
)

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse, summary="Send a prompt to Ollama within a session")
async def post_chat(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Process a user prompt with session context via Ollama and store in SQLite."""
    return await process_chat_turn(settings, payload)


@router.get("/sessions", response_model=List[SessionResponse], summary="List all chat sessions")
def get_sessions(settings: Settings = Depends(get_settings)) -> List[SessionResponse]:
    """Return all stored chat sessions ordered by recent activity."""
    return list_chat_sessions(settings)


@router.post(
    "/sessions",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new chat session",
)
def post_session(
    payload: SessionCreateRequest | None = None,
    settings: Settings = Depends(get_settings),
) -> SessionResponse:
    """Create and persist a new chat session."""
    return create_chat_session(settings, payload or SessionCreateRequest())


@router.patch(
    "/sessions/{session_id}",
    response_model=SessionResponse,
    summary="Rename or update a chat session",
)
def patch_session(
    session_id: str,
    payload: SessionUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> SessionResponse:
    """Update a session's name or status."""
    return update_chat_session(settings, session_id, payload)


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a chat session and its conversation history",
)
def remove_session(
    session_id: str,
    settings: Settings = Depends(get_settings),
) -> Response:
    """Delete a chat session and cascade-delete its messages."""
    delete_chat_session(settings, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/history/{session_id}",
    response_model=ChatHistoryResponse,
    summary="Get conversation history for a session",
)
def get_history(
    session_id: str,
    settings: Settings = Depends(get_settings),
) -> ChatHistoryResponse:
    """Retrieve ordered message history for a specific session."""
    return get_chat_history(settings, session_id)


@router.delete(
    "/history/{session_id}",
    response_model=ClearHistoryResponse,
    summary="Clear all messages in a session",
)
def clear_history(
    session_id: str,
    settings: Settings = Depends(get_settings),
) -> ClearHistoryResponse:
    """Clear conversation messages for a session while keeping the session active."""
    return clear_chat_history(settings, session_id)


@router.get(
    "/metrics",
    response_model=InferenceMetricsResponse,
    summary="Get real aggregated inference metrics from SQLite",
)
def get_metrics(settings: Settings = Depends(get_settings)) -> InferenceMetricsResponse:
    """Return real latency and token usage statistics across stored turns."""
    return get_chat_metrics(settings)
