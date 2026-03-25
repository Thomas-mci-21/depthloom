#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from irvin_bot.personas import find_source_record, load_persona_bundle
from irvin_bot.utils import dump_markdown, ensure_dir, iso_now, slugify

try:
    from crawl4ai import AsyncWebCrawler  # type: ignore
except ImportError:  # pragma: no cover
    AsyncWebCrawler = None


def extract_markdown(result: object) -> str:
    markdown = getattr(result, "markdown", None)
    if isinstance(markdown, str) and markdown.strip():
        return markdown
    if markdown is not None:
        for attribute in ("fit_markdown", "raw_markdown", "markdown", "content"):
            value = getattr(markdown, attribute, None)
            if isinstance(value, str) and value.strip():
                return value
    cleaned_html = getattr(result, "cleaned_html", None)
    if isinstance(cleaned_html, str) and cleaned_html.strip():
        return cleaned_html
    raise RuntimeError("Crawl4AI did not return markdown content.")


async def capture(url: str) -> str:
    if AsyncWebCrawler is None:
        raise SystemExit("crawl4ai is not installed. Run `python3 -m pip install -e .[crawl]` first.")
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url=url)
    return extract_markdown(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch a public web page with Crawl4AI and store persona-scoped Markdown.")
    parser.add_argument("--persona-id", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--url", help="Override the URL recorded in sources_manifest.csv.")
    args = parser.parse_args()

    bundle = load_persona_bundle(args.persona_id, ROOT)
    source_record = find_source_record(bundle, args.source_id)
    url = args.url or source_record["origin"]
    markdown = asyncio.run(capture(url))

    output_dir = ensure_dir(bundle.root / "knowledge" / "public" / args.source_id)
    output_path = output_dir / f"{source_record['citation_label']}__{slugify(source_record['title'])}.md"
    metadata = {
        "persona_id": args.persona_id,
        "source_id": args.source_id,
        "source_type": source_record["source_type"],
        "title": source_record["title"],
        "author_or_speaker": source_record["author_or_speaker"],
        "origin": url,
        "rights_flag": source_record["rights_flag"],
        "citation_label": source_record["citation_label"],
        "captured_at": iso_now(),
    }
    output_path.write_text(dump_markdown(metadata, markdown), encoding="utf-8")

    print(json.dumps({"persona_id": args.persona_id, "source_id": args.source_id, "output": str(output_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

