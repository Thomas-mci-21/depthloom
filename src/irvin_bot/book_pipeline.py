from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from irvin_bot.utils import dump_markdown, ensure_dir, iso_now, load_markdown, slugify, write_jsonl

try:
    from bs4 import BeautifulSoup  # type: ignore
except ImportError:  # pragma: no cover
    BeautifulSoup = None

try:
    from ebooklib import ITEM_DOCUMENT, epub  # type: ignore
except ImportError:  # pragma: no cover
    ITEM_DOCUMENT = None
    epub = None

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None


CHAPTER_LINE = re.compile(r"^(chapter|part|section)\s+[\w\d]+.*$", re.IGNORECASE | re.MULTILINE)
ZH_CHAPTER_LINE = re.compile(r"^第[一二三四五六七八九十百千万0-9]+[章节部].*$", re.MULTILINE)
MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


class MissingDependencyError(RuntimeError):
    pass


@dataclass
class Section:
    title: str
    anchor: str
    content: str


def normalize_text(text: str) -> str:
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def promote_chapter_markers(text: str) -> str:
    def _prefix(match: re.Match[str]) -> str:
        return f"## {match.group(0).strip()}"

    promoted = CHAPTER_LINE.sub(_prefix, text)
    promoted = ZH_CHAPTER_LINE.sub(_prefix, promoted)
    return promoted


def split_markdown_sections(text: str, fallback_title: str) -> list[Section]:
    prepared = promote_chapter_markers(normalize_text(text))
    matches = list(MARKDOWN_HEADING.finditer(prepared))
    if not matches:
        return [Section(title=fallback_title, anchor="section-001", content=prepared)]

    sections: list[Section] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(prepared)
        raw_block = prepared[start:end].strip()
        title = match.group(2).strip()
        sections.append(Section(title=title, anchor=f"section-{index + 1:03d}-{slugify(title)}", content=raw_block))
    return sections


def _extract_from_epub(input_path: Path) -> str:
    if epub is None or BeautifulSoup is None:
        raise MissingDependencyError("EPUB support needs ebooklib and beautifulsoup4.")

    book = epub.read_epub(str(input_path))
    parts: list[str] = []
    for item in book.get_items():
        if item.get_type() != ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        text = soup.get_text("\n", strip=True)
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _extract_from_pdf(input_path: Path) -> str:
    if PdfReader is None:
        raise MissingDependencyError("PDF support needs pypdf.")

    reader = PdfReader(str(input_path))
    pages: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = normalize_text(page.extract_text() or "")
        if text:
            pages.append(f"## Page {page_number}\n\n{text}")
    return "\n\n".join(pages)


def extract_source_text(input_path: Path) -> str:
    suffix = input_path.suffix.lower()
    if suffix in {".md", ".txt"}:
        return normalize_text(input_path.read_text(encoding="utf-8"))
    if suffix == ".epub":
        return normalize_text(_extract_from_epub(input_path))
    if suffix == ".pdf":
        return normalize_text(_extract_from_pdf(input_path))
    raise ValueError(f"Unsupported input type: {input_path.suffix}")


def render_section_markdown(metadata: dict[str, Any], section: Section) -> str:
    return dump_markdown(metadata, section.content.strip())


def normalize_source(
    *,
    input_path: Path,
    persona_id: str,
    source_record: dict[str, str],
    output_root: Path,
) -> list[Path]:
    raw_text = extract_source_text(input_path)
    sections = split_markdown_sections(raw_text, source_record["title"])
    written_paths: list[Path] = []

    for index, section in enumerate(sections, start=1):
        metadata = {
            "persona_id": persona_id,
            "source_id": source_record["id"],
            "source_type": source_record["source_type"],
            "title": source_record["title"],
            "author_or_speaker": source_record["author_or_speaker"],
            "origin": source_record["origin"],
            "rights_flag": source_record["rights_flag"],
            "citation_label": source_record["citation_label"],
            "source_anchor": section.anchor,
            "generated_at": iso_now(),
            "input_file": str(input_path),
        }
        filename = f"{source_record['citation_label']}__{index:03d}-{slugify(section.anchor)}.md"
        output_path = ensure_dir(output_root) / filename
        output_path.write_text(render_section_markdown(metadata, section), encoding="utf-8")
        written_paths.append(output_path)

    return written_paths


def build_dify_chunk_text(record: dict[str, Any], body: str) -> str:
    header = [
        f"persona_id: {record['persona_id']}",
        f"source_id: {record['source_id']}",
        f"citation_label: {record['citation_label']}",
        f"origin: {record['origin']}",
        f"source_anchor: {record['source_anchor']}",
        f"title: {record['title']}",
        "",
    ]
    return "\n".join(header) + body.strip()


def _chunk_paragraphs(paragraphs: list[str], max_chars: int, overlap_paragraphs: int) -> list[str]:
    chunks: list[str] = []
    index = 0
    while index < len(paragraphs):
        size = 0
        current: list[str] = []
        cursor = index
        while cursor < len(paragraphs):
            paragraph = paragraphs[cursor]
            prospective = size + len(paragraph) + (2 if current else 0)
            if current and prospective > max_chars:
                break
            current.append(paragraph)
            size = prospective
            cursor += 1

        if not current:
            current.append(paragraphs[cursor])
            cursor += 1

        chunks.append("\n\n".join(current))
        index = max(cursor - overlap_paragraphs, index + 1)
    return chunks


def chunk_markdown_document(
    input_path: Path,
    output_path: Path,
    *,
    max_chars: int = 1200,
    overlap_paragraphs: int = 1,
) -> list[dict[str, Any]]:
    metadata, body = load_markdown(input_path)
    sections = split_markdown_sections(body, metadata.get("title", input_path.stem))
    records: list[dict[str, Any]] = []

    for section_index, section in enumerate(sections, start=1):
        paragraphs = [part.strip() for part in re.split(r"\n{2,}", section.content) if part.strip()]
        if not paragraphs:
            continue
        chunks = _chunk_paragraphs(paragraphs, max_chars=max_chars, overlap_paragraphs=overlap_paragraphs)
        for chunk_index, chunk_body in enumerate(chunks, start=1):
            source_anchor = f"{section.anchor}-chunk-{chunk_index:02d}"
            document_name = (
                f"{metadata['citation_label']}__{metadata['source_id']}__"
                f"{section_index:03d}-{chunk_index:02d}"
            )
            record = {
                "id": document_name,
                "persona_id": metadata["persona_id"],
                "source_id": metadata["source_id"],
                "source_type": metadata["source_type"],
                "title": metadata["title"],
                "author_or_speaker": metadata["author_or_speaker"],
                "origin": metadata["origin"],
                "rights_flag": metadata["rights_flag"],
                "citation_label": metadata["citation_label"],
                "source_anchor": source_anchor,
                "document_name": document_name,
                "text": build_dify_chunk_text({**metadata, "source_anchor": source_anchor}, chunk_body),
                "generated_at": iso_now(),
            }
            records.append(record)

    write_jsonl(output_path, records)
    return records

