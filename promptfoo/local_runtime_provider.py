from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from depthloom.domain import ChatRequest
from depthloom.infrastructure import MissingProviderConfigurationError
from depthloom.runtime import build_runtime

_RUNTIME_CACHE: dict[str, Any] = {}


def _runtime(persona_id: str) -> Any:
    if persona_id not in _RUNTIME_CACHE:
        _RUNTIME_CACHE[persona_id] = build_runtime(persona_id, root=ROOT)
    return _RUNTIME_CACHE[persona_id]


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    context = context or {}
    vars_ = context.get("vars", {})
    persona_id = vars_.get("persona_id", "yalom")
    try:
        runtime = _runtime(persona_id)
        response = runtime.chat_service.respond(
            ChatRequest(
                persona_id=persona_id,
                message=prompt,
                session_id=f"promptfoo-{uuid.uuid4().hex}",
            ),
            runtime.bundle.spec,
        )
        return {"output": json.dumps(response.to_dict(), ensure_ascii=False)}
    except MissingProviderConfigurationError as exc:
        return {
            "error": str(exc),
            "output": json.dumps(
                {
                    "answer": "",
                    "citations": [],
                    "safety_flags": [],
                    "mode": "reflective",
                    "used_sources": [],
                    "session_id": "promptfoo-missing-provider",
                },
                ensure_ascii=False,
            ),
        }
