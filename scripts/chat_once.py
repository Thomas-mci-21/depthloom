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

from irvin_bot.dify import build_app_key_env_name, call_chat_message, normalize_chat_response, resolve_persona_app_key


def main() -> int:
    parser = argparse.ArgumentParser(description="Send one blocking message to a Dify Chat App.")
    parser.add_argument("--persona-id", required=True)
    parser.add_argument("--message", required=True)
    parser.add_argument("--conversation-id")
    parser.add_argument("--user", default="local-cli")
    parser.add_argument("--base-url", default=os.getenv("DIFY_BASE_URL", "http://localhost/v1"))
    parser.add_argument("--api-key")
    args = parser.parse_args()

    api_key = args.api_key or resolve_persona_app_key(args.persona_id)
    if not api_key:
        env_name = build_app_key_env_name(args.persona_id)
        raise SystemExit(f"Missing app API key. Set {env_name} or pass --api-key.")

    response = call_chat_message(
        base_url=args.base_url,
        api_key=api_key,
        message=args.message,
        user=args.user,
        conversation_id=args.conversation_id,
    )
    print(json.dumps(normalize_chat_response(response, args.message), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
