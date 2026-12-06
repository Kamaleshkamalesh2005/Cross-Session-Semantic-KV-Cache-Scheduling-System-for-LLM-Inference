"""Three-tier KV-cache storage abstraction (GPU Hot, RAM Warm, SSD Cold)."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Optional
import zlib

from app.core.config import Settings

BYTES_PER_MB = 1024 * 1024

# Default simulated architecture descriptor for Llama 3.2 1B (16 layers, 8 KV heads, 64 head_dim, fp16)
DEFAULT_KV_ARCHITECTURE = {
    "model_revision": "ollama-llama3.2-1b-q4_k_m",
    "tokenizer_id": "llama3.2-deterministic-subword",
    "tokenizer_version": "1.0",
    "num_layers": 16,
    "num_kv_heads": 8,
    "head_dim": 64,
    "dtype": "fp16",
    "kv_layout": "BHND",
    "attention_mode": "causal_sdpa",
    "max_seq_len": 8192,
    "system_prompt_hash": hashlib.sha256(b"default_system_context").hexdigest()[:16],
}


@dataclass
class KVPromptDescriptor:
    """Deterministic tokenized & KV-tensor footprint descriptor for a prompt."""

    token_ids: list[int]
    token_count: int
    prefix_hash: str
    cache_size_bytes: int
    recomputation_cost_ms: float
    model_id: str
    model_revision: str
    tokenizer_id: str
    tokenizer_version: str
    num_layers: int
    num_kv_heads: int
    head_dim: int
    dtype: str
    kv_layout: str
    position_offset: int
    attention_mode: str
    system_prompt_hash: str
    max_seq_len: int


def tokenize_prompt_deterministic(prompt: str) -> list[int]:
    """Deterministically map prompt tokens to integer IDs preserving exact prefix structure."""
    pieces = re.findall(r"\w+|[^\w\s]", prompt.strip().lower())
    if not pieces:
        return []
    return [int(zlib.crc32(piece.encode("utf-8")) % 128000) for piece in pieces]


def compute_kv_tensor_bytes(
    token_count: int,
    num_layers: int = 16,
    num_kv_heads: int = 8,
    head_dim: int = 64,
    dtype: str = "fp16",
) -> int:
    """Compute theoretical KV-cache tensor footprint in bytes: 2 * L * H_kv * N * D * dtype_bytes."""
    dtype_bytes = 2 if dtype in {"fp16", "bf16"} else 4
    effective_tokens = max(1, token_count)
    return 2 * num_layers * num_kv_heads * effective_tokens * head_dim * dtype_bytes


def build_kv_descriptor(
    prompt: str,
    settings: Settings,
    measured_latency_ms: Optional[float] = None,
    position_offset: int = 0,
    attention_mode: str = "causal_sdpa",
    system_prompt_hash: Optional[str] = None,
) -> KVPromptDescriptor:
    """Construct a complete inference-state & KV metadata descriptor for a prompt."""
    token_ids = tokenize_prompt_deterministic(prompt)
    token_count = len(token_ids)
    prefix_hash = hashlib.sha256(
        json.dumps(token_ids).encode("utf-8")
    ).hexdigest()[:24]

    num_layers = DEFAULT_KV_ARCHITECTURE["num_layers"]
    num_kv_heads = DEFAULT_KV_ARCHITECTURE["num_kv_heads"]
    head_dim = DEFAULT_KV_ARCHITECTURE["head_dim"]
    dtype = DEFAULT_KV_ARCHITECTURE["dtype"]

    cache_size_bytes = compute_kv_tensor_bytes(
        token_count=token_count,
        num_layers=num_layers,
        num_kv_heads=num_kv_heads,
        head_dim=head_dim,
        dtype=dtype,
    )
    estimated_prefill_ms = (
        float(measured_latency_ms)
        if measured_latency_ms is not None and measured_latency_ms > 0
        else round(18.0 + token_count * 4.5, 2)
    )

    return KVPromptDescriptor(
        token_ids=token_ids,
        token_count=token_count,
        prefix_hash=prefix_hash,
        cache_size_bytes=cache_size_bytes,
        recomputation_cost_ms=estimated_prefill_ms,
        model_id=settings.OLLAMA_MODEL,
        model_revision=DEFAULT_KV_ARCHITECTURE["model_revision"],
        tokenizer_id=DEFAULT_KV_ARCHITECTURE["tokenizer_id"],
        tokenizer_version=DEFAULT_KV_ARCHITECTURE["tokenizer_version"],
        num_layers=num_layers,
        num_kv_heads=num_kv_heads,
        head_dim=head_dim,
        dtype=dtype,
        kv_layout=DEFAULT_KV_ARCHITECTURE["kv_layout"],
        position_offset=position_offset,
        attention_mode=attention_mode,
        system_prompt_hash=system_prompt_hash or DEFAULT_KV_ARCHITECTURE["system_prompt_hash"],
        max_seq_len=DEFAULT_KV_ARCHITECTURE["max_seq_len"],
    )


def get_tier_capacities_bytes(settings: Settings) -> dict[str, int]:
    """Return configured tier capacities in bytes for GPU, RAM, and SSD."""
    return {
        "GPU": int(settings.CACHE_GPU_CAPACITY_MB * BYTES_PER_MB),
        "RAM": int(settings.CACHE_RAM_CAPACITY_MB * BYTES_PER_MB),
        "SSD": int(settings.CACHE_SSD_CAPACITY_MB * BYTES_PER_MB),
    }


def write_cold_ssd_artifact(cold_dir: Path, entry: dict[str, Any]) -> str:
    """Persist simulated KV-cache metadata artifact onto SSD cold storage."""
    cold_dir.mkdir(parents=True, exist_ok=True)
    file_path = cold_dir / f"{entry['cache_id']}.kvmeta.json"
    payload = {
        "cache_id": entry["cache_id"],
        "model_id": entry["model_id"],
        "model_revision": entry["model_revision"],
        "prefix_hash": entry["prefix_hash"],
        "token_ids": entry["token_ids"],
        "cache_size_bytes": entry["cache_size_bytes"],
        "execution_mode": entry.get("execution_mode", "simulated_kv_management"),
        "note": "Simulated cold-tier metadata artifact (Ollama does not export raw KV tensors).",
    }
    file_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(file_path)


def remove_cold_ssd_artifact(cold_file_path: Optional[str]) -> None:
    """Remove an SSD cold-tier artifact file when promoted or evicted."""
    if not cold_file_path:
        return
    path = Path(cold_file_path)
    if path.exists() and path.is_file():
        path.unlink()


def sync_tier_storage_artifact(
    cold_dir: Path,
    entry: dict[str, Any],
    target_tier: str,
) -> Optional[str]:
    """Ensure SSD cold artifacts exist iff entry resides in SSD Cold Cache."""
    if target_tier == "SSD":
        return write_cold_ssd_artifact(cold_dir, entry)
    remove_cold_ssd_artifact(entry.get("cold_file_path"))
    return None
