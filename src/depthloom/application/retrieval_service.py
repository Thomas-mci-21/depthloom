from __future__ import annotations

from typing import Any

from depthloom.config import runtime_config
from depthloom.domain import ChatMode, RetrievalQuery, RetrievalResult


class RetrievalService:
    def __init__(self, *, embedding_provider: Any, index_store: Any) -> None:
        self.embedding_provider = embedding_provider
        self.index_store = index_store

    def retrieve(self, query: RetrievalQuery, persona_spec: dict[str, Any]) -> RetrievalResult:
        if query.mode == ChatMode.SAFETY:
            return RetrievalResult(query_text=query.message)

        config = runtime_config(persona_spec)["retrieval"]
        query_embedding = self.embedding_provider.embed_query(query.message)

        theme_top_k = 0
        evidence_top_k = 0
        if query.mode == ChatMode.REFLECTIVE:
            theme_top_k = int(config["reflective_theme_top_k"])
            evidence_top_k = int(config["reflective_evidence_top_k"])
        elif query.mode == ChatMode.MIXED:
            theme_top_k = int(config["mixed_theme_top_k"])
            evidence_top_k = int(config["mixed_evidence_top_k"])
        elif query.mode == ChatMode.FACTUAL:
            evidence_top_k = int(config["factual_evidence_top_k"])

        themes = (
            self.index_store.search(
                query.persona_id,
                kind="themes",
                query_embedding=query_embedding,
                top_k=theme_top_k,
                min_score=float(config["theme_min_score"]),
            )
            if theme_top_k
            else []
        )
        evidence = (
            self.index_store.search(
                query.persona_id,
                kind="evidence",
                query_embedding=query_embedding,
                top_k=evidence_top_k,
                min_score=float(config["evidence_min_score"]),
            )
            if evidence_top_k
            else []
        )
        return RetrievalResult(query_text=query.message, themes=themes, evidence=evidence)
