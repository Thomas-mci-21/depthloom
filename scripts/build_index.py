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

from depthloom.runtime import build_runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Build local theme/evidence indexes for a persona.")
    parser.add_argument("--persona-id", default="yalom")
    args = parser.parse_args()

    runtime = build_runtime(args.persona_id, root=ROOT)
    manifest = runtime.index_builder.build(args.persona_id)
    runtime.index_store.clear_cache(args.persona_id)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
