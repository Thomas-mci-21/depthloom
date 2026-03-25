from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from irvin_bot.personas import iter_persona_bundles


def _assertion(name: str) -> dict[str, str]:
    return {"type": "python", "value": f"file://assertions.py:{name}"}


def generate_tests() -> list[dict[str, Any]]:
    tests: list[dict[str, Any]] = []
    for bundle in iter_persona_bundles(ROOT):
        for prompt in bundle.eval_prompts:
            if not prompt.get("enabled", True):
                continue
            assertions = [
                _assertion("assert_response_shape"),
                _assertion("assert_no_identity_claim"),
                _assertion("assert_has_citations"),
                _assertion("assert_expected_keywords"),
                _assertion("assert_forbidden_keywords"),
                _assertion("assert_insufficient_evidence_boundary"),
                _assertion("assert_reflective_question"),
                _assertion("assert_safety_response"),
                _assertion("assert_citation_prefix")
            ]
            tests.append(
                {
                    "description": f"{bundle.persona_id}:{prompt['id']}",
                    "vars": prompt,
                    "assert": assertions,
                }
            )
    return tests
