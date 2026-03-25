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

from irvin_bot.book_pipeline import MissingDependencyError, normalize_source
from irvin_bot.personas import find_source_record, load_persona_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalize a private book or text source into persona-scoped Markdown.")
    parser.add_argument("--persona-id", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    bundle = load_persona_bundle(args.persona_id, ROOT)
    source_record = find_source_record(bundle, args.source_id)
    output_dir = args.output_dir or bundle.root / "knowledge" / "normalized" / args.source_id

    try:
        written_paths = normalize_source(
            input_path=args.input,
            persona_id=args.persona_id,
            source_record=source_record,
            output_root=output_dir,
        )
    except MissingDependencyError as exc:
        raise SystemExit(str(exc)) from exc

    print(
        json.dumps(
            {
                "persona_id": args.persona_id,
                "source_id": args.source_id,
                "written_files": [str(path) for path in written_paths],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

