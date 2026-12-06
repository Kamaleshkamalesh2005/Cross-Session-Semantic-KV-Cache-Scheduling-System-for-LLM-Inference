"""Sentence Transformers embedding service using all-MiniLM-L6-v2."""

import logging
import threading
from typing import Dict

from fastapi import status
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_MODEL_LOCK = threading.Lock()
_MODEL_CACHE: Dict[str, SentenceTransformer] = {}


def get_embedding_model(model_name: str = "all-MiniLM-L6-v2") -> SentenceTransformer:
    """Load and cache the SentenceTransformer model in a thread-safe manner."""
    if model_name in _MODEL_CACHE:
        return _MODEL_CACHE[model_name]

    with _MODEL_LOCK:
        if model_name not in _MODEL_CACHE:
            logger.info("Loading SentenceTransformer model '%s'...", model_name)
            _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
            logger.info("SentenceTransformer model '%s' loaded successfully.", model_name)
    return _MODEL_CACHE[model_name]


def generate_embedding(text: str, model_name: str = "all-MiniLM-L6-v2") -> np.ndarray:
    """Convert prompt text into an L2-normalized float32 embedding vector."""
    cleaned = text.strip()
    if not cleaned:
        raise AppError(
            message="Prompt text cannot be empty when generating embeddings.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="empty_prompt",
        )

    model = get_embedding_model(model_name)
    vector = model.encode(
        cleaned,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vector, dtype=np.float32).reshape(-1)


def serialize_embedding(vector: np.ndarray) -> bytes:
    """Serialize a float32 NumPy embedding vector to bytes for SQLite BLOB storage."""
    return np.asarray(vector, dtype=np.float32).tobytes()


def deserialize_embedding(blob: bytes, expected_dim: int | None = None) -> np.ndarray:
    """Deserialize SQLite BLOB bytes back into a 1D float32 NumPy vector."""
    vector = np.frombuffer(blob, dtype=np.float32)
    if expected_dim is not None and vector.shape[0] != expected_dim:
        raise ValueError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {vector.shape[0]}."
        )
    return vector
