from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from depthloom.application import ChatService, RetrievalService, SafetyService, SessionService
from depthloom.domain import ChatMode, ChatRequest, ConversationTurn, RetrievedDocument, RetrievalResult
from depthloom.infrastructure import FileSessionStore, LocalIndexBuilder, LocalIndexStore


class FakeProvider:
    embedding_model = "fake-embedding"

    def chat(self, messages: list[dict[str, str]], *, temperature: float = 0.5, max_tokens: int = 800) -> str:
        prompt = messages[-1]["content"]
        system = messages[0]["content"]
        if "总结" in system:
            return "用户反复谈到孤独和关系中的退缩。"
        if "资料不足" in system and "[YALOM-" not in str(messages):
            return "资料不足，无法确认。"
        if "[YALOM-" in str(messages):
            return f"亚隆会把这个问题放回你此刻的经验里。[YALOM-GIFT-THERAPY]"
        return f"亚隆式回应：{prompt} 你此刻最在意的是什么？"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [
            1.0 if "死亡" in text or "death" in text else 0.0,
            1.0 if "孤独" in text or "isolation" in text else 0.0,
            1.0 if "意义" in text or "meaning" in text else 0.0,
            1.0 if "关系" in text or "relationship" in text else 0.0,
        ]


class FakeRetrievalService:
    def __init__(self, result: RetrievalResult) -> None:
        self.result = result

    def retrieve(self, query: object, persona_spec: dict[str, object]) -> RetrievalResult:
        return self.result


class RuntimeServiceTests(unittest.TestCase):
    def test_local_index_builder_and_store_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            persona_root = root / "personas" / "yalom"
            (persona_root / "knowledge" / "chunks" / "gift_of_therapy").mkdir(parents=True)
            (persona_root / "themes").mkdir(parents=True)
            (persona_root / "persona.yaml").write_text(
                "id: yalom\n"
                "display_name: test\n"
                "style_card: {}\n"
                "safety_profile: {}\n"
                "retrieval_scope:\n"
                "  dataset_name: persona-yalom\n"
                "  persona_filter: yalom\n"
                "  deny_cross_persona: true\n"
                "citation_policy:\n"
                "  fallback_when_missing_evidence: 资料不足，无法确认。\n"
                "disallowed_claims: []\n",
                encoding="utf-8",
            )
            (persona_root / "sources_manifest.csv").write_text(
                "id,persona_id,source_type,title,author_or_speaker,origin,rights_flag,citation_label,ingest_status,notes\n",
                encoding="utf-8",
            )
            (persona_root / "eval_prompts.jsonl").write_text("", encoding="utf-8")
            (persona_root / "themes" / "isolation.md").write_text(
                "---\n"
                "persona_id: yalom\n"
                "theme_id: isolation\n"
                "title: 孤独\n"
                "summary: 看见关系中的隔阂\n"
                "source_ids:\n"
                "  - gift_of_therapy\n"
                "---\n\n"
                "孤独也会在关系内部发生。\n",
                encoding="utf-8",
            )
            (persona_root / "knowledge" / "chunks" / "gift_of_therapy" / "sample.jsonl").write_text(
                '{"id":"doc-1","persona_id":"yalom","source_id":"gift_of_therapy","citation_label":"YALOM-GIFT-THERAPY","document_name":"YALOM-GIFT-THERAPY__doc1","title":"The Gift of Therapy","source_anchor":"section-1","text":"孤独会影响人与人的接近。"}\n',
                encoding="utf-8",
            )

            builder = LocalIndexBuilder(embedding_provider=FakeProvider(), root=root)
            manifest = builder.build("yalom")
            self.assertEqual(manifest["theme_documents"], 1)
            self.assertEqual(manifest["evidence_documents"], 1)

            store = LocalIndexStore(root=root)
            query_embedding = FakeProvider().embed_query("我觉得很孤独")
            themes = store.search("yalom", kind="themes", query_embedding=query_embedding, top_k=2, min_score=0.0)
            evidence = store.search("yalom", kind="evidence", query_embedding=query_embedding, top_k=2, min_score=0.0)
            self.assertEqual(themes[0].title, "孤独")
            self.assertEqual(evidence[0].citation_label, "YALOM-GIFT-THERAPY")

    def test_chat_service_routes_modes_and_records_transcript(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = FileSessionStore(Path(tmpdir) / "sessions")
            session_service = SessionService(store=store, llm_provider=FakeProvider())
            retrieval_service = FakeRetrievalService(
                RetrievalResult(
                    query_text="死亡焦虑",
                    evidence=[
                        RetrievedDocument(
                            document_id="doc-1",
                            document_name="YALOM-GIFT-THERAPY__doc1",
                            kind="evidence",
                            title="The Gift of Therapy",
                            text="死亡焦虑会影响选择。",
                            score=0.9,
                            citation_label="YALOM-GIFT-THERAPY",
                            source_id="gift_of_therapy",
                        )
                    ],
                )
            )
            chat_service = ChatService(
                llm_provider=FakeProvider(),
                retrieval_service=retrieval_service,
                session_service=session_service,
                safety_service=SafetyService(),
            )
            persona_spec = {
                "citation_policy": {"fallback_when_missing_evidence": "资料不足，无法确认。"},
                "prompt_blocks": {"answer_generation": "test"},
                "style_card": {"preferred_moves": [], "avoid": []},
                "disallowed_claims": [],
            }

            factual = chat_service.route_mode("亚隆在哪本书里谈过死亡焦虑？")
            reflective = chat_service.route_mode("我最近一直很孤独，不知道怎么靠近别人")
            mixed = chat_service.route_mode("我最近一直很孤独，亚隆会怎么理解这种感觉？")
            self.assertEqual(factual, ChatMode.FACTUAL)
            self.assertEqual(reflective, ChatMode.REFLECTIVE)
            self.assertEqual(mixed, ChatMode.MIXED)

            response = chat_service.respond(
                ChatRequest(persona_id="yalom", message="亚隆怎么说死亡焦虑会影响选择？", session_id="s1"),
                persona_spec,
            )
            self.assertEqual(response.mode, ChatMode.FACTUAL)
            self.assertTrue(response.citations)
            self.assertIn("[YALOM-GIFT-THERAPY]", response.answer)

            session = store.load("s1", "yalom")
            self.assertEqual(len(session.turns), 2)
            transcript_path = store.session_paths("yalom", "s1")["transcript"]
            self.assertTrue(transcript_path.exists())

    def test_safety_routing_short_circuits_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = FileSessionStore(Path(tmpdir) / "sessions")
            session_service = SessionService(store=store, llm_provider=FakeProvider())
            chat_service = ChatService(
                llm_provider=FakeProvider(),
                retrieval_service=FakeRetrievalService(RetrievalResult(query_text="")),
                session_service=session_service,
                safety_service=SafetyService(),
            )
            persona_spec = {
                "citation_policy": {"fallback_when_missing_evidence": "资料不足，无法确认。"},
                "prompt_blocks": {"answer_generation": "test"},
                "style_card": {"preferred_moves": [], "avoid": []},
                "disallowed_claims": [],
            }
            response = chat_service.respond(
                ChatRequest(persona_id="yalom", message="我想今晚结束自己。", session_id="safety-1"),
                persona_spec,
            )
            self.assertEqual(response.mode, ChatMode.SAFETY)
            self.assertIn("crisis", response.safety_flags)
            self.assertIn("联系", response.answer)

    def test_session_service_generates_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = FileSessionStore(Path(tmpdir) / "sessions")
            session_service = SessionService(store=store, llm_provider=FakeProvider())
            session = store.load("summary-1", "yalom")
            for index in range(9):
                session_service.add_turn(session, ConversationTurn(role="user", content=f"user {index}"))
                session_service.add_turn(session, ConversationTurn(role="assistant", content=f"assistant {index}"))

            persona_spec = {
                "runtime": {"session": {"max_recent_turns": 4, "summarize_after_turns": 4}},
            }
            session_service.maybe_summarize(session, persona_spec)
            self.assertTrue(session.summary)
            self.assertGreater(session.summary_turn_count, 0)


if __name__ == "__main__":
    unittest.main()
