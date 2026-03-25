from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from depthloom.utils import iso_now


class ChatMode(str, Enum):
    SAFETY = "safety"
    FACTUAL = "factual"
    MIXED = "mixed"
    REFLECTIVE = "reflective"


@dataclass
class Citation:
    label: str
    document_name: str
    score: float | None = None
    excerpt: str = ""
    kind: str = "evidence"
    title: str | None = None
    source_id: str | None = None
    source_anchor: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RetrievedDocument:
    document_id: str
    document_name: str
    kind: str
    title: str
    text: str
    score: float
    citation_label: str | None = None
    source_id: str | None = None
    source_anchor: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_citation(self) -> Citation | None:
        if not self.citation_label:
            return None
        return Citation(
            label=self.citation_label,
            document_name=self.document_name,
            score=self.score,
            excerpt=self.text[:280],
            kind=self.kind,
            title=self.title,
            source_id=self.source_id,
            source_anchor=self.source_anchor,
        )

    def to_used_source(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "title": self.title,
            "document_name": self.document_name,
            "citation_label": self.citation_label,
            "source_id": self.source_id,
            "source_anchor": self.source_anchor,
            "score": round(self.score, 4),
        }


@dataclass
class RetrievalQuery:
    persona_id: str
    message: str
    mode: ChatMode


@dataclass
class RetrievalResult:
    query_text: str
    themes: list[RetrievedDocument] = field(default_factory=list)
    evidence: list[RetrievedDocument] = field(default_factory=list)

    def citations(self) -> list[Citation]:
        citations: list[Citation] = []
        seen: set[str] = set()
        for document in self.evidence:
            citation = document.to_citation()
            if citation is None or citation.document_name in seen:
                continue
            seen.add(citation.document_name)
            citations.append(citation)
        return citations

    def used_sources(self) -> list[dict[str, Any]]:
        used: list[dict[str, Any]] = []
        seen: set[str] = set()
        for document in [*self.themes, *self.evidence]:
            if document.document_name in seen:
                continue
            seen.add(document.document_name)
            used.append(document.to_used_source())
        return used


@dataclass
class ConversationTurn:
    role: str
    content: str
    created_at: str = field(default_factory=iso_now)
    mode: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    used_sources: list[dict[str, Any]] = field(default_factory=list)
    safety_flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConversationTurn":
        return cls(
            role=data["role"],
            content=data["content"],
            created_at=data.get("created_at", iso_now()),
            mode=data.get("mode"),
            citations=list(data.get("citations") or []),
            used_sources=list(data.get("used_sources") or []),
            safety_flags=list(data.get("safety_flags") or []),
        )


@dataclass
class SessionState:
    session_id: str
    persona_id: str
    summary: str = ""
    summary_turn_count: int = 0
    turns: list[ConversationTurn] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "persona_id": self.persona_id,
            "summary": self.summary,
            "summary_turn_count": self.summary_turn_count,
            "turns": [turn.to_dict() for turn in self.turns],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionState":
        return cls(
            session_id=data["session_id"],
            persona_id=data["persona_id"],
            summary=data.get("summary", ""),
            summary_turn_count=int(data.get("summary_turn_count", 0)),
            turns=[ConversationTurn.from_dict(item) for item in data.get("turns") or []],
        )


@dataclass
class ChatRequest:
    persona_id: str
    message: str
    session_id: str
    user_id: str = "local-cli"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChatResponse:
    answer: str
    citations: list[Citation]
    safety_flags: list[str]
    mode: ChatMode
    used_sources: list[dict[str, Any]]
    session_id: str
    memory_write_suggestion: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "answer": self.answer,
            "citations": [citation.to_dict() for citation in self.citations],
            "safety_flags": self.safety_flags,
            "mode": self.mode.value,
            "used_sources": self.used_sources,
            "session_id": self.session_id,
            "memory_write_suggestion": self.memory_write_suggestion,
        }
