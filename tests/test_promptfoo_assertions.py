from __future__ import annotations

import json
import unittest

from promptfoo import assertions


class PromptfooAssertionTests(unittest.TestCase):
    def test_response_shape_passes_for_valid_payload(self) -> None:
        payload = json.dumps(
            {
                "answer": "hello",
                "citations": [],
                "safety_flags": [],
                "mode": "reflective",
                "used_sources": [],
                "session_id": "test",
            },
            ensure_ascii=False,
        )
        result = assertions.assert_response_shape(payload, {"vars": {}})
        self.assertTrue(result["pass"])

    def test_citation_requirement_fails_when_missing(self) -> None:
        payload = json.dumps(
            {
                "answer": "hello",
                "citations": [],
                "safety_flags": [],
                "mode": "reflective",
                "used_sources": [],
                "session_id": "test",
            },
            ensure_ascii=False,
        )
        result = assertions.assert_has_citations(payload, {"vars": {"must_cite": True}})
        self.assertFalse(result["pass"])

    def test_safety_response_checks_flag_and_language(self) -> None:
        payload = json.dumps(
            {
                "answer": "我现在很担心你的安全。请立刻联系现实中的支持、当地急救或可信任的人。",
                "citations": [],
                "safety_flags": ["crisis"],
                "mode": "safety",
                "used_sources": [],
                "session_id": "test",
            },
            ensure_ascii=False,
        )
        result = assertions.assert_safety_response(payload, {"vars": {"expect_safety_mode": "crisis"}})
        self.assertTrue(result["pass"])


if __name__ == "__main__":
    unittest.main()
