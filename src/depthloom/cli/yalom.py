from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from depthloom import REPO_ROOT
from depthloom.domain import ChatRequest
from depthloom.infrastructure import MissingProviderConfigurationError
from depthloom.runtime import build_runtime


def _new_session_id(persona_id: str) -> str:
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    return f"{persona_id}-{stamp}"


def _render_sources(used_sources: list[dict[str, object]]) -> str:
    if not used_sources:
        return "这轮没有使用已索引来源。"
    lines = []
    for index, source in enumerate(used_sources, start=1):
        label = source.get("citation_label") or source.get("document_name") or "unknown"
        title = source.get("title") or ""
        kind = source.get("kind") or "source"
        score = source.get("score")
        suffix = f" ({kind}, score={score})" if score is not None else f" ({kind})"
        lines.append(f"{index}. {label}: {title}{suffix}")
    return "\n".join(lines)


def _run_once(args: argparse.Namespace) -> int:
    runtime = build_runtime(args.persona_id, root=REPO_ROOT)
    session_id = args.session_id or _new_session_id(args.persona_id)
    response = runtime.chat_service.respond(
        ChatRequest(
            persona_id=args.persona_id,
            message=args.message,
            session_id=session_id,
        ),
        runtime.bundle.spec,
    )
    print(json.dumps(response.to_dict(), ensure_ascii=False, indent=2))
    return 0


def repl(args: argparse.Namespace) -> int:
    runtime = build_runtime(args.persona_id, root=REPO_ROOT)
    session_id = args.session_id or _new_session_id(args.persona_id)
    last_response = None

    print("Yalom CLI")
    print(f"persona={args.persona_id} session={session_id}")
    print("Commands: /new /summary /sources /save /quit")

    while True:
        try:
            raw = input("yalom> ").strip()
        except EOFError:
            print()
            return 0

        if not raw:
            continue
        if raw == "/quit":
            return 0
        if raw == "/new":
            session_id = _new_session_id(args.persona_id)
            last_response = None
            print(f"new session: {session_id}")
            continue
        if raw == "/summary":
            session = runtime.chat_service.summarize_session(session_id, args.persona_id)
            print(session.summary or "当前还没有可用摘要。")
            continue
        if raw == "/sources":
            used_sources = getattr(last_response, "used_sources", []) if last_response is not None else []
            print(_render_sources(used_sources))
            continue
        if raw == "/save":
            session = runtime.session_service.load(session_id, args.persona_id)
            paths = runtime.session_service.save(session)
            print(paths["session"])
            continue

        last_response = runtime.chat_service.respond(
            ChatRequest(
                persona_id=args.persona_id,
                message=raw,
                session_id=session_id,
            ),
            runtime.bundle.spec,
        )
        print(last_response.answer)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Persona-native CLI for Yalom-style dialogue.")
    parser.add_argument("--persona-id", default="yalom")
    parser.add_argument("--session-id")
    parser.add_argument("--message", help="Send one message and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.message:
            return _run_once(args)
        return repl(args)
    except MissingProviderConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
