"""Strict KV-cache compatibility validation independent of semantic similarity."""

from dataclasses import dataclass
from typing import Any, Optional

from app.core.config import Settings
from app.models.cache import (
    SIMULATED_MODE_NOTICE,
    CompatibilityCheckItem,
    CompatibilityCheckResponse,
)
from app.services.cache_storage import build_kv_descriptor


@dataclass
class IncomingInferenceContext:
    """Inference-state parameters of an incoming request for KV compatibility checks."""

    prompt: str
    token_ids: list[int]
    model_id: str
    model_revision: str
    tokenizer_id: str
    tokenizer_version: str
    position_offset: int
    attention_mode: str
    system_prompt_hash: str
    num_layers: int
    num_kv_heads: int
    head_dim: int
    dtype: str
    kv_layout: str


def longest_common_token_prefix(tokens_a: list[int], tokens_b: list[int]) -> int:
    """Return exact token prefix length matching from index 0."""
    limit = min(len(tokens_a), len(tokens_b))
    matched = 0
    for idx in range(limit):
        if tokens_a[idx] != tokens_b[idx]:
            break
        matched += 1
    return matched


def build_incoming_context(
    prompt: str,
    settings: Settings,
    overrides: Optional[dict[str, Any]] = None,
) -> IncomingInferenceContext:
    """Build an IncomingInferenceContext using runtime defaults plus optional overrides."""
    desc = build_kv_descriptor(prompt, settings)
    ov = overrides or {}
    return IncomingInferenceContext(
        prompt=prompt.strip(),
        token_ids=desc.token_ids,
        model_id=ov.get("model_id") or desc.model_id,
        model_revision=ov.get("model_revision") or desc.model_revision,
        tokenizer_id=ov.get("tokenizer_id") or desc.tokenizer_id,
        tokenizer_version=ov.get("tokenizer_version") or desc.tokenizer_version,
        position_offset=int(ov.get("position_offset", desc.position_offset)),
        attention_mode=ov.get("attention_mode") or desc.attention_mode,
        system_prompt_hash=ov.get("system_prompt_hash") or desc.system_prompt_hash,
        num_layers=int(ov.get("num_layers") or desc.num_layers),
        num_kv_heads=int(ov.get("num_kv_heads") or desc.num_kv_heads),
        head_dim=int(ov.get("head_dim") or desc.head_dim),
        dtype=ov.get("dtype") or desc.dtype,
        kv_layout=ov.get("kv_layout") or desc.kv_layout,
    )


def validate_kv_compatibility(
    incoming: IncomingInferenceContext,
    cached_entry: dict[str, Any],
    min_prefix_tokens: int = 3,
) -> CompatibilityCheckResponse:
    """Validate all 6 strict KV-cache reuse requirements against a cached entry."""
    checks: list[CompatibilityCheckItem] = []
    rejection_reasons: list[str] = []

    # 1. Model and model revision
    model_ok = (
        incoming.model_id == cached_entry["model_id"]
        and incoming.model_revision == cached_entry["model_revision"]
    )
    checks.append(
        CompatibilityCheckItem(
            name="Model & Revision",
            passed=model_ok,
            expected=f"{cached_entry['model_id']} ({cached_entry['model_revision']})",
            actual=f"{incoming.model_id} ({incoming.model_revision})",
            detail=(
                "Model identifier and revision match."
                if model_ok
                else "Model or model revision mismatch prevents KV tensor reuse."
            ),
        )
    )
    if not model_ok:
        rejection_reasons.append("Model or revision mismatch")

    # 2. Tokenizer compatibility
    tokenizer_ok = (
        incoming.tokenizer_id == cached_entry["tokenizer_id"]
        and incoming.tokenizer_version == cached_entry["tokenizer_version"]
    )
    checks.append(
        CompatibilityCheckItem(
            name="Tokenizer Compatibility",
            passed=tokenizer_ok,
            expected=f"{cached_entry['tokenizer_id']} v{cached_entry['tokenizer_version']}",
            actual=f"{incoming.tokenizer_id} v{incoming.tokenizer_version}",
            detail=(
                "Tokenizer family and version match."
                if tokenizer_ok
                else "Incompatible tokenizer ID or version."
            ),
        )
    )
    if not tokenizer_ok:
        rejection_reasons.append("Tokenizer mismatch")

    # 3. Exact compatible token prefix
    cached_tokens: list[int] = cached_entry["token_ids"]
    matched_prefix = longest_common_token_prefix(incoming.token_ids, cached_tokens)
    required_prefix = min(min_prefix_tokens, len(cached_tokens), len(incoming.token_ids))
    prefix_ok = matched_prefix > 0 and matched_prefix >= max(1, required_prefix)
    prefix_ratio = (
        round(matched_prefix / max(1, len(incoming.token_ids)), 4)
    )
    checks.append(
        CompatibilityCheckItem(
            name="Exact Token Prefix",
            passed=prefix_ok,
            expected=f">= {max(1, required_prefix)} leading matching tokens",
            actual=f"{matched_prefix} matching prefix token(s)",
            detail=(
                f"Exact leading prefix of {matched_prefix} token(s) aligns at identical positions."
                if prefix_ok
                else (
                    "Leading tokens diverge (semantic similarity alone cannot bypass token prefix alignment)."
                )
            ),
        )
    )
    if not prefix_ok:
        rejection_reasons.append(
            f"Exact token prefix insufficient ({matched_prefix}/{max(1, required_prefix)} tokens)"
        )

    # 4. Position and attention context
    position_ok = (
        incoming.position_offset == cached_entry["position_offset"]
        and incoming.attention_mode == cached_entry["attention_mode"]
        and incoming.system_prompt_hash == cached_entry["system_prompt_hash"]
    )
    checks.append(
        CompatibilityCheckItem(
            name="Position & Attention Context",
            passed=position_ok,
            expected=(
                f"pos={cached_entry['position_offset']}, "
                f"attn={cached_entry['attention_mode']}, "
                f"sys={cached_entry['system_prompt_hash'][:8]}"
            ),
            actual=(
                f"pos={incoming.position_offset}, "
                f"attn={incoming.attention_mode}, "
                f"sys={incoming.system_prompt_hash[:8]}"
            ),
            detail=(
                "RoPE position offset, attention mode, and system context hash match."
                if position_ok
                else "Position offset, attention mask/mode, or system context differs."
            ),
        )
    )
    if not position_ok:
        rejection_reasons.append("Position or attention context mismatch")

    # 5. KV tensor dimensions and configuration
    dims_ok = (
        incoming.num_layers == cached_entry["num_layers"]
        and incoming.num_kv_heads == cached_entry["num_kv_heads"]
        and incoming.head_dim == cached_entry["head_dim"]
        and incoming.dtype == cached_entry["dtype"]
        and incoming.kv_layout == cached_entry["kv_layout"]
    )
    checks.append(
        CompatibilityCheckItem(
            name="KV Tensor Configuration",
            passed=dims_ok,
            expected=(
                f"L={cached_entry['num_layers']}, H_kv={cached_entry['num_kv_heads']}, "
                f"D={cached_entry['head_dim']}, {cached_entry['dtype']}, {cached_entry['kv_layout']}"
            ),
            actual=(
                f"L={incoming.num_layers}, H_kv={incoming.num_kv_heads}, "
                f"D={incoming.head_dim}, {incoming.dtype}, {incoming.kv_layout}"
            ),
            detail=(
                "KV tensor layer/head/dimension/dtype layout matches."
                if dims_ok
                else "KV tensor shape, dtype, or memory layout mismatch."
            ),
        )
    )
    if not dims_ok:
        rejection_reasons.append("KV tensor configuration mismatch")

    # 6. Inference-state & active storage requirements
    state_ok = (
        cached_entry["storage_tier"] != "EVICTED"
        and len(incoming.token_ids) <= cached_entry["max_seq_len"]
    )
    checks.append(
        CompatibilityCheckItem(
            name="Inference State & Tier Availability",
            passed=state_ok,
            expected=f"Active tier (!= EVICTED), seq_len <= {cached_entry['max_seq_len']}",
            actual=f"tier={cached_entry['storage_tier']}, seq_len={len(incoming.token_ids)}",
            detail=(
                "Entry is active and within context window; validated in simulated KV mode (Ollama does not inject external KV tensors)."
                if state_ok
                else "Entry is evicted or exceeds model max sequence length."
            ),
        )
    )
    if not state_ok:
        rejection_reasons.append("Entry evicted or exceeds sequence length")

    is_compatible = all(c.passed for c in checks)
    summary_reason = (
        f"Compatible in simulated KV mode ({matched_prefix} exact prefix tokens matched across all 6 checks)."
        if is_compatible
        else f"Incompatible for KV reuse: {'; '.join(rejection_reasons)}."
    )

    return CompatibilityCheckResponse(
        cache_id=cached_entry["cache_id"],
        incoming_prompt=incoming.prompt,
        cached_prompt=cached_entry["prompt_preview"],
        is_compatible=is_compatible,
        matched_prefix_tokens=matched_prefix,
        incoming_token_count=len(incoming.token_ids),
        cached_token_count=len(cached_tokens),
        prefix_match_ratio=prefix_ratio,
        checks=checks,
        rejection_reasons=rejection_reasons,
        summary_reason=summary_reason,
        execution_mode="simulated_kv_management",
        mode_notice=SIMULATED_MODE_NOTICE,
    )
