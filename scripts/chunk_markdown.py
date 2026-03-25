#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from irvin_bot.book_pipeline import chunk_markdown_document
from irvin_bot.personas import load_persona_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description="Chunk normalized/public Markdown into Dify-ready JSONL.")
    parser.add_argument("--persona-id", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--public", action="store_true", help="Read from knowledge/public instead of knowledge/normalized.")
    parser.add_argument("--max-chars", type=int, default=1200)
    parser.add_argument("--overlap-paragraphs", type=int, default=1)
    args = parser.parse_args()

    bundle = load_persona_bundle(args.persona_id, ROOT)
    source_folder = "public" if args.public else "normalized"
    source_dir = bundle.root / "knowledge" / source_folder / args.source_id
    if not source_dir.exists():
        raise SystemExit(f"Source directory not found: {source_dir}")

    output_dir = bundle.root / "knowledge" / "chunks" / args.source_id
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, object]] = []

    for markdown_path in sorted(source_dir.glob("*.md")):
        if markdown_path.name == "README.md":
            continue
        output_path = output_dir / f"{markdown_path.stem}.jsonl"
        records = chunk_markdown_document(
            markdown_path,
            output_path,
            max_chars=args.max_chars,
            overlap_paragraphs=args.overlap_paragraphs,
        )
        summaries.append({"input": str(markdown_path), "output": str(output_path), "chunks": len(records)})

    print(json.dumps({"persona_id": args.persona_id, "source_id": args.source_id, "files": summaries}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

