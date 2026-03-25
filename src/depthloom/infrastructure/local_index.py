from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from depthloom import REPO_ROOT
from depthloom.domain import RetrievedDocument
from depthloom.personas import load_persona_bundle
from depthloom.utils import ensure_dir, iso_now, load_markdown, read_jsonl, write_jsonl


@dataclass
class IndexedCorpus:
    metadata: list[dict[str, Any]]
    embeddings: np.ndarray


def _document_row(
    *,
    document_id: str,
    document_name: str,
    kind: str,
    title: str,
    text: str,
    citation_label: str | None,
    source_id: str | None,
    source_anchor: str | None,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    return {
        "document_id": document_id,
        "document_name": document_name,
        "kind": kind,
        "title": title,
        "text": text,
        "citation_label": citation_label,
        "source_id": source_id,
        "source_anchor": source_anchor,
        "metadata": metadata,
    }


def _theme_text(metadata: dict[str, Any], body: str) -> str:
    sections = [metadata.get("title", ""), metadata.get("summary", ""), body.strip()]
    return "\n\n".join(section for section in sections if section)


def load_theme_documents(persona_root: Path, persona_id: str) -> list[dict[str, Any]]:
    theme_root = persona_root / "themes"
    if not theme_root.exists():
        return []

    rows: list[dict[str, Any]] = []
    for path in sorted(theme_root.glob("*.md")):
        if path.name == "README.md":
            continue
        metadata, body = load_markdown(path)
        if metadata.get("persona_id") and metadata["persona_id"] != persona_id:
            continue
        rows.append(
            _document_row(
                document_id=metadata.get("theme_id", path.stem),
                document_name=metadata.get("document_name", f"theme::{path.stem}"),
                kind="theme",
                title=metadata.get("title", path.stem),
                text=_theme_text(metadata, body),
                citation_label=None,
                source_id=metadata.get("source_ids", [None])[0] if metadata.get("source_ids") else None,
                source_anchor=None,
                metadata=metadata,
            )
        )
    return rows


def load_evidence_documents(persona_root: Path, persona_id: str) -> list[dict[str, Any]]:
    chunk_root = persona_root / "knowledge" / "chunks"
    if not chunk_root.exists():
        return []

    rows: list[dict[str, Any]] = []
    for jsonl_path in sorted(chunk_root.glob("**/*.jsonl")):
        for record in read_jsonl(jsonl_path):
            if record.get("persona_id") != persona_id:
                continue
            rows.append(
                _document_row(
                    document_id=record["id"],
                    document_name=record["document_name"],
                    kind="evidence",
                    title=record["title"],
                    text=record["text"],
                    citation_label=record.get("citation_label"),
                    source_id=record.get("source_id"),
                    source_anchor=record.get("source_anchor"),
                    metadata={key: value for key, value in record.items() if key != "text"},
                )
            )
    return rows


def _save_embeddings(path: Path, embeddings: list[list[float]]) -> None:
    ensure_dir(path.parent)
    if not embeddings:
        np.save(path, np.zeros((0, 0), dtype=np.float32))
        return
    np.save(path, np.array(embeddings, dtype=np.float32))


def _load_embeddings(path: Path) -> np.ndarray:
    if not path.exists():
        return np.zeros((0, 0), dtype=np.float32)
    return np.load(path)


class LocalIndexBuilder:
    def __init__(self, *, embedding_provider: Any, root: Path = REPO_ROOT) -> None:
        self.embedding_provider = embedding_provider
        self.root = root

    def build(self, persona_id: str) -> dict[str, Any]:
        bundle = load_persona_bundle(persona_id, self.root)
        index_dir = ensure_dir(bundle.root / "index")

        theme_rows = load_theme_documents(bundle.root, persona_id)
        evidence_rows = load_evidence_documents(bundle.root, persona_id)

        theme_embeddings = self.embedding_provider.embed_texts([row["text"] for row in theme_rows])
        evidence_embeddings = self.embedding_provider.embed_texts([row["text"] for row in evidence_rows])

        write_jsonl(index_dir / "themes_meta.jsonl", theme_rows)
        write_jsonl(index_dir / "evidence_meta.jsonl", evidence_rows)
        _save_embeddings(index_dir / "themes_embeddings.npy", theme_embeddings)
        _save_embeddings(index_dir / "evidence_embeddings.npy", evidence_embeddings)

        manifest = {
            "persona_id": persona_id,
            "theme_documents": len(theme_rows),
            "evidence_documents": len(evidence_rows),
            "created_at": iso_now(),
            "embedding_model": getattr(self.embedding_provider, "embedding_model", "custom"),
        }
        (index_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return manifest


class LocalIndexStore:
    def __init__(self, *, root: Path = REPO_ROOT) -> None:
        self.root = root
        self._cache: dict[tuple[str, str], IndexedCorpus] = {}

    def _index_dir(self, persona_id: str) -> Path:
        return self.root / "personas" / persona_id / "index"

    def _load_corpus(self, persona_id: str, kind: str) -> IndexedCorpus:
        cache_key = (persona_id, kind)
        if cache_key in self._cache:
            return self._cache[cache_key]

        index_dir = self._index_dir(persona_id)
        metadata_path = index_dir / f"{kind}_meta.jsonl"
        embeddings_path = index_dir / f"{kind}_embeddings.npy"
        corpus = IndexedCorpus(
            metadata=read_jsonl(metadata_path) if metadata_path.exists() else [],
            embeddings=_load_embeddings(embeddings_path),
        )
        self._cache[cache_key] = corpus
        return corpus

    def clear_cache(self, persona_id: str | None = None) -> None:
        if persona_id is None:
            self._cache.clear()
            return
        for key in [key for key in self._cache if key[0] == persona_id]:
            self._cache.pop(key, None)

    def search(
        self,
        persona_id: str,
        *,
        kind: str,
        query_embedding: list[float],
        top_k: int,
        min_score: float,
    ) -> list[RetrievedDocument]:
        corpus = self._load_corpus(persona_id, kind)
        if not corpus.metadata or corpus.embeddings.size == 0:
            return []

        query = np.array(query_embedding, dtype=np.float32)
        if corpus.embeddings.shape[1] != query.shape[0]:
            raise RuntimeError(
                f"Embedding size mismatch for {persona_id}/{kind}: "
                f"{corpus.embeddings.shape[1]} != {query.shape[0]}"
            )

        doc_norms = np.linalg.norm(corpus.embeddings, axis=1)
        query_norm = np.linalg.norm(query)
        if query_norm == 0:
            return []

        scores = corpus.embeddings @ query / ((doc_norms * query_norm) + 1e-8)
        ranked_indexes = np.argsort(scores)[::-1]

        results: list[RetrievedDocument] = []
        for index in ranked_indexes[:top_k]:
            score = float(scores[index])
            if score < min_score:
                continue
            row = corpus.metadata[int(index)]
            results.append(
                RetrievedDocument(
                    document_id=row["document_id"],
                    document_name=row["document_name"],
                    kind=row["kind"],
                    title=row["title"],
                    text=row["text"],
                    score=score,
                    citation_label=row.get("citation_label"),
                    source_id=row.get("source_id"),
                    source_anchor=row.get("source_anchor"),
                    metadata=dict(row.get("metadata") or {}),
                )
            )
        return results
