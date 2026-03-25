from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any


DEFAULT_RUNTIME_CONFIG: dict[str, Any] = {
    "provider": {
        "type": "openai_compatible",
        "api_key_env": "OPENAI_API_KEY",
        "base_url_env": "OPENAI_BASE_URL",
        "chat_model_env": "OPENAI_CHAT_MODEL",
        "embedding_model_env": "OPENAI_EMBEDDING_MODEL",
        "default_base_url": "https://api.openai.com/v1",
        "default_chat_model": "gpt-4.1-mini",
        "default_embedding_model": "text-embedding-3-small",
    },
    "retrieval": {
        "reflective_theme_top_k": 2,
        "reflective_evidence_top_k": 1,
        "mixed_theme_top_k": 2,
        "mixed_evidence_top_k": 2,
        "factual_evidence_top_k": 4,
        "theme_min_score": 0.2,
        "evidence_min_score": 0.22,
    },
    "session": {
        "max_recent_turns": 6,
        "summarize_after_turns": 8,
    },
    "response": {
        "append_citations_in_factual": True,
        "append_citations_in_mixed": True,
    },
    "storage": {
        "index_dir": "personas/{persona_id}/index",
        "sessions_dir": "sessions/{persona_id}",
        "themes_dir": "personas/{persona_id}/themes",
    },
}


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged


def runtime_config(spec: dict[str, Any]) -> dict[str, Any]:
    return _merge_dicts(DEFAULT_RUNTIME_CONFIG, spec.get("runtime") or {})


def resolve_runtime_path(
    spec: dict[str, Any],
    key: str,
    *,
    root: Path,
    persona_id: str,
) -> Path:
    config = runtime_config(spec)
    template = config["storage"][key]
    return root / template.format(persona_id=persona_id)
