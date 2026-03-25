#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from irvin_bot.dify import DifyKnowledgeClient
from irvin_bot.personas import load_persona_bundle
from irvin_bot.utils import read_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload persona-scoped chunk JSONL into a Dify Knowledge Base.")
    parser.add_argument("--persona-id", required=True)
    parser.add_argument("--dataset-name")
    parser.add_argument("--dataset-id")
    parser.add_argument("--source-id")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--base-url", default=os.getenv("DIFY_BASE_URL", "http://localhost/v1"))
    parser.add_argument("--api-key", default=os.getenv("DIFY_KNOWLEDGE_API_KEY"))
    args = parser.parse_args()

    if not args.api_key:
        raise SystemExit("Missing DIFY_KNOWLEDGE_API_KEY.")

    bundle = load_persona_bundle(args.persona_id, ROOT)
    chunk_root = bundle.root / "knowledge" / "chunks"
    if not chunk_root.exists():
        raise SystemExit(f"Chunk directory not found: {chunk_root}")

    client = DifyKnowledgeClient(base_url=args.base_url, api_key=args.api_key)
    dataset_name = args.dataset_name or bundle.spec["retrieval_scope"]["dataset_name"]
    dataset = {"id": args.dataset_id} if args.dataset_id else client.ensure_dataset(
        dataset_name,
        description=f"{args.persona_id} persona knowledge base",
    )
    dataset_id = dataset["id"]

    existing_documents = {document.get("name") for document in client.list_documents(dataset_id)}
    uploaded: list[str] = []
    skipped: list[str] = []

    for jsonl_path in sorted(chunk_root.glob("**/*.jsonl")):
        if args.source_id and jsonl_path.parent.name != args.source_id:
            continue
        for record in read_jsonl(jsonl_path):
            name = record["document_name"]
            if name in existing_documents:
                skipped.append(name)
                continue
            if args.dry_run:
                uploaded.append(name)
                continue
            client.upload_text_document(dataset_id, name=name, text=record["text"])
            uploaded.append(name)

    print(
        json.dumps(
            {
                "persona_id": args.persona_id,
                "dataset_id": dataset_id,
                "dataset_name": dataset_name,
                "uploaded": uploaded,
                "skipped": skipped,
                "dry_run": args.dry_run,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

