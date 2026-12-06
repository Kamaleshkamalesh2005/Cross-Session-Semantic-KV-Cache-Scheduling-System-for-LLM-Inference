"""Chat orchestration service tying SQLite session state to Ollama LLM inference."""

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.database.chat_repository import (
    clear_session_messages,
    create_session,
    delete_session,
    get_inference_metrics,
    get_session,
    get_session_messages,
    list_sessions,
    save_chat_turn,
    update_session,
)
from app.models.chat import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ClearHistoryResponse,
    InferenceMetricsResponse,
    ProcessingStep,
    SessionCreateRequest,
    SessionResponse,
    SessionUpdateRequest,
)
from app.database.cache_repository import list_cache_entries
from app.services.cache_storage import remove_cold_ssd_artifact
from app.services.clustering_service import recompute_clusters
from app.services.kv_cache_manager import rebalance_tiers, schedule_prompt_kv_entry
from app.services.llm_service import generate_chat_completion
from app.services.semantic_service import embed_and_index_prompt, resolve_threshold


def list_chat_sessions(settings: Settings) -> list[SessionResponse]:
    """Return all persisted chat sessions."""
    rows = list_sessions(settings.resolved_database_path)
    return [SessionResponse(**row) for row in rows]


def create_chat_session(
    settings: Settings,
    payload: SessionCreateRequest,
) -> SessionResponse:
    """Create a new chat session in SQLite."""
    row = create_session(
        settings.resolved_database_path,
        name=payload.name,
        color=payload.color,
    )
    return SessionResponse(**row)


def update_chat_session(
    settings: Settings,
    session_id: str,
    payload: SessionUpdateRequest,
) -> SessionResponse:
    """Rename or update status of an existing chat session."""
    if payload.name is not None and not payload.name.strip():
        raise AppError(
            message="Session name cannot be empty.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="invalid_session_name",
        )
    row = update_session(
        settings.resolved_database_path,
        session_id=session_id,
        name=payload.name,
        status=payload.status,
    )
    return SessionResponse(**row)


def delete_chat_session(settings: Settings, session_id: str) -> None:
    """Delete a chat session and all its messages, then clean up cold artifacts and clusters."""
    db_path = settings.resolved_database_path
    session_entries = list_cache_entries(db_path, session_id=session_id, include_evicted=True)
    for entry in session_entries:
        remove_cold_ssd_artifact(entry.get("cold_file_path"))
    delete_session(db_path, session_id)
    recompute_clusters(db_path, resolve_threshold(settings))
    rebalance_tiers(settings)


def get_chat_history(settings: Settings, session_id: str) -> ChatHistoryResponse:
    """Fetch session metadata and ordered message history from SQLite."""
    db_path = settings.resolved_database_path
    session = get_session(db_path, session_id)
    messages = get_session_messages(db_path, session_id)
    return ChatHistoryResponse(
        session=SessionResponse(**session),
        messages=[ChatMessageResponse(**m) for m in messages],
    )


def clear_chat_history(settings: Settings, session_id: str) -> ClearHistoryResponse:
    """Clear all messages for a session while preserving the session, then update clusters."""
    db_path = settings.resolved_database_path
    deleted = clear_session_messages(db_path, session_id)
    recompute_clusters(db_path, resolve_threshold(settings))
    return ClearHistoryResponse(session_id=session_id, deleted_messages=deleted)


def get_chat_metrics(settings: Settings) -> InferenceMetricsResponse:
    """Return real aggregated inference metrics from SQLite."""
    metrics = get_inference_metrics(settings.resolved_database_path)
    return InferenceMetricsResponse(**metrics)


async def process_chat_turn(settings: Settings, payload: ChatRequest) -> ChatResponse:
    """Send prompt with session history to Ollama and persist the real exchange."""
    clean_prompt = payload.prompt.strip()
    if not clean_prompt:
        raise AppError(
            message="Prompt cannot be empty.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="empty_prompt",
        )

    db_path = settings.resolved_database_path
    session = (
        get_session(db_path, payload.session_id)
        if payload.session_id
        else create_session(db_path)
    )

    prior_messages = get_session_messages(db_path, session["id"])
    ollama_messages = [
        {"role": msg["role"], "content": msg["content"]}
        for msg in prior_messages
    ]
    ollama_messages.append({"role": "user", "content": clean_prompt})

    llm_result = await generate_chat_completion(settings, ollama_messages)

    user_msg, assistant_msg = save_chat_turn(
        db_path=db_path,
        session_id=session["id"],
        user_content=clean_prompt,
        assistant_content=llm_result.content,
        model=llm_result.model,
        latency_ms=llm_result.latency_ms,
        prompt_tokens=llm_result.prompt_tokens,
        completion_tokens=llm_result.completion_tokens,
        tokens_per_sec=llm_result.tokens_per_sec,
    )
    semantic_analysis = embed_and_index_prompt(
        settings=settings,
        prompt=clean_prompt,
        session_id=session["id"],
        message_id=user_msg["id"],
    )
    scheduling_decision = schedule_prompt_kv_entry(
        settings=settings,
        prompt=clean_prompt,
        session_id=session["id"],
        prompt_id=semantic_analysis.prompt_id,
        measured_latency_ms=llm_result.latency_ms,
        semantic_matches=[m.model_dump() for m in semantic_analysis.top_matches],
    )
    updated_session = get_session(db_path, session["id"])

    top_match = (
        semantic_analysis.top_matches[0]
        if semantic_analysis.top_matches
        else None
    )
    similarity_detail = (
        f"Top match: {top_match.similarity_percentage:.1f}% ({top_match.session_name})"
        if top_match
        else "No prior prompts indexed yet"
    )

    steps = [
        ProcessingStep(
            label="Generated Embeddings",
            status="completed",
            detail=f"{semantic_analysis.embedding_model} ({semantic_analysis.embedding_dim}d)",
        ),
        ProcessingStep(
            label=(
                f"Found Cache Candidate ({top_match.similarity:.2f})"
                if top_match and top_match.meets_threshold
                else "Checked Cross-Session Similarity"
            ),
            status="completed",
            detail=similarity_detail,
        ),
        ProcessingStep(
            label="Validated KV Compatibility",
            status="completed",
            detail=scheduling_decision.compatibility_result,
        ),
        ProcessingStep(
            label=f"Scheduled in {scheduling_decision.selected_tier} Tier ({scheduling_decision.selected_algorithm})",
            status="completed",
            detail=scheduling_decision.scheduling_reason,
        ),
        ProcessingStep(
            label="Generated Response via Ollama",
            status="completed",
            detail=f"{llm_result.model} · {llm_result.latency_ms:.0f} ms",
        ),
    ]

    return ChatResponse(
        session=SessionResponse(**updated_session),
        user_message=ChatMessageResponse(**user_msg),
        assistant_message=ChatMessageResponse(**assistant_msg),
        processing_steps=steps,
        semantic_analysis=semantic_analysis,
        scheduling_decision=scheduling_decision,
    )
