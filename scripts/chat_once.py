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

from depthloom.domain import ChatRequest
from depthloom.runtime import build_runtime


def main() -> int:
    parser = argparse.ArgumentParser(description="Send one blocking message to the local DepthLoom runtime.")
    parser.add_argument("--persona-id", default="yalom")
    parser.add_argument("--message", required=True)
    parser.add_argument("--session-id", default="chat-once")
    args = parser.parse_args()

    runtime = build_runtime(args.persona_id, root=ROOT)
    response = runtime.chat_service.respond(
        ChatRequest(
            persona_id=args.persona_id,
            message=args.message,
            session_id=args.session_id,
        ),
        runtime.bundle.spec,
    )
    print(json.dumps(response.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
