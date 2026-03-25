from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from irvin_bot.dify import call_chat_message, normalize_chat_response, resolve_persona_app_key


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    context = context or {}
    vars_ = context.get("vars", {})
    persona_id = vars_.get("persona_id", "yalom")
    base_url = os.getenv("DIFY_BASE_URL", "http://localhost/v1")
    api_key = resolve_persona_app_key(persona_id)
    if not api_key:
        return {
            "error": f"Missing DIFY app API key for persona `{persona_id}`.",
            "output": json.dumps(
                {
                    "answer": "",
                    "citations": [],
                    "safety_flags": [],
                    "memory_write_suggestion": None,
                },
                ensure_ascii=False,
            ),
        }

    response = call_chat_message(
        base_url=base_url,
        api_key=api_key,
        message=prompt,
        user=f"promptfoo-{persona_id}",
    )
    return {
        "output": json.dumps(normalize_chat_response(response, prompt), ensure_ascii=False),
    }

