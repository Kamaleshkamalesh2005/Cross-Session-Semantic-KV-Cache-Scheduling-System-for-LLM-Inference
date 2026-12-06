"""Ollama LLM integration service for chat inference and status probing."""

from dataclasses import dataclass
import logging
import time
from typing import Any, Optional

from fastapi import status
import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.models.health import OllamaHealth

logger = logging.getLogger(__name__)


@dataclass
class LLMGenerationResult:
    """Structured result returned from a real Ollama chat completion call."""

    content: str
    model: str
    latency_ms: float
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    tokens_per_sec: Optional[float]


async def probe_ollama(base_url: str, configured_model: str) -> OllamaHealth:
    """Probe the local Ollama server via GET /api/tags."""
    tags_url = f"{base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(tags_url)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        logger.debug("Ollama probe failed for %s: %s", tags_url, exc)
        return OllamaHealth(
            status="unreachable",
            base_url=base_url,
            configured_model=configured_model,
            model_available=None,
            error=str(exc),
        )
    except ValueError as exc:
        return OllamaHealth(
            status="unreachable",
            base_url=base_url,
            configured_model=configured_model,
            model_available=None,
            error=f"Invalid JSON from Ollama: {exc}",
        )

    models = payload.get("models", [])
    model_names = [m.get("name", "") for m in models if isinstance(m, dict)]
    model_available = any(
        name == configured_model or name.startswith(f"{configured_model}:")
        for name in model_names
    )
    return OllamaHealth(
        status="reachable",
        base_url=base_url,
        configured_model=configured_model,
        model_available=model_available,
    )


async def generate_chat_completion(
    settings: Settings,
    messages: list[dict[str, str]],
) -> LLMGenerationResult:
    """Send conversation messages to local Ollama /api/chat and return the real reply."""
    chat_url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    request_payload: dict[str, Any] = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
    }

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
            response = await client.post(chat_url, json=request_payload)
    except httpx.TimeoutException as exc:
        raise ExternalServiceError(
            message=f"Ollama request timed out after {settings.OLLAMA_TIMEOUT_SECONDS:.0f}s.",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="ollama_timeout",
            details=str(exc),
        ) from exc
    except httpx.ConnectError as exc:
        raise ExternalServiceError(
            message=f"Cannot connect to Ollama at {settings.OLLAMA_BASE_URL}. Ensure 'ollama serve' is running.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="ollama_unreachable",
            details=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise ExternalServiceError(
            message="Failed to communicate with Ollama API.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="ollama_http_error",
            details=str(exc),
        ) from exc

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

    if response.status_code >= 400:
        detail_text = response.text
        try:
            err_json = response.json()
            detail_text = err_json.get("error", detail_text)
        except ValueError:
            pass
        raise ExternalServiceError(
            message=f"Ollama returned HTTP {response.status_code}: {detail_text}",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="ollama_api_error",
            details={"ollama_status": response.status_code, "detail": detail_text},
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise ExternalServiceError(
            message="Ollama returned invalid JSON response.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="ollama_invalid_response",
            details=str(exc),
        ) from exc

    message_obj = data.get("message") if isinstance(data, dict) else None
    assistant_text = message_obj.get("content") if isinstance(message_obj, dict) else None
    if not isinstance(assistant_text, str) or not assistant_text.strip():
        raise ExternalServiceError(
            message="Ollama returned an empty response.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="ollama_empty_response",
            details=data,
        )

    prompt_tokens = data.get("prompt_eval_count")
    completion_tokens = data.get("eval_count")
    eval_duration_ns = data.get("eval_duration")
    tokens_per_sec: Optional[float] = None
    if (
        isinstance(completion_tokens, int)
        and isinstance(eval_duration_ns, (int, float))
        and eval_duration_ns > 0
    ):
        tokens_per_sec = round(completion_tokens / (eval_duration_ns / 1_000_000_000.0), 2)

    return LLMGenerationResult(
        content=assistant_text.strip(),
        model=str(data.get("model") or settings.OLLAMA_MODEL),
        latency_ms=elapsed_ms,
        prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
        completion_tokens=completion_tokens if isinstance(completion_tokens, int) else None,
        tokens_per_sec=tokens_per_sec,
    )
