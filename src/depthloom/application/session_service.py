from __future__ import annotations

from typing import Any

from depthloom.config import runtime_config
from depthloom.domain import ConversationTurn, SessionState


class SessionService:
    def __init__(self, *, store: Any, llm_provider: Any) -> None:
        self.store = store
        self.llm_provider = llm_provider

    def load(self, session_id: str, persona_id: str) -> SessionState:
        return self.store.load(session_id, persona_id)

    def save(self, session: SessionState) -> dict[str, Any]:
        return self.store.save(session)

    def add_turn(self, session: SessionState, turn: ConversationTurn) -> SessionState:
        session.turns.append(turn)
        self.save(session)
        return session

    def context_messages(self, session: SessionState, persona_spec: dict[str, Any]) -> list[dict[str, str]]:
        config = runtime_config(persona_spec)["session"]
        recent_turns = session.turns[-int(config["max_recent_turns"]):]
        messages: list[dict[str, str]] = []
        if session.summary:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "这是当前会话到目前为止的摘要。"
                        "请把它当作背景，而不是逐字引用的文本：\n"
                        f"{session.summary}"
                    ),
                }
            )
        for turn in recent_turns:
            messages.append({"role": turn.role, "content": turn.content})
        return messages

    def maybe_summarize(self, session: SessionState, persona_spec: dict[str, Any]) -> SessionState:
        config = runtime_config(persona_spec)["session"]
        max_recent_turns = int(config["max_recent_turns"])
        summarize_after_turns = int(config["summarize_after_turns"])
        if len(session.turns) - session.summary_turn_count < summarize_after_turns:
            return session

        cutoff = max(0, len(session.turns) - max_recent_turns)
        if cutoff <= session.summary_turn_count:
            return session

        turns_to_summarize = session.turns[:cutoff]
        if not turns_to_summarize:
            return session

        transcript = "\n".join(f"{turn.role}: {turn.content}" for turn in turns_to_summarize)
        summary = self.llm_provider.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "请把下面的对话总结成一段简洁的会话背景。"
                        "重点保留：用户反复出现的议题、情绪、未完成的问题、已经形成的共识。"
                        "不要做诊断，不要凭空推断，不要加项目符号。"
                    ),
                },
                {"role": "user", "content": transcript},
            ],
            temperature=0.2,
            max_tokens=280,
        ).strip()
        session.summary = summary
        session.summary_turn_count = cutoff
        self.save(session)
        return session

    def summarize_now(self, session: SessionState) -> SessionState:
        if not session.turns:
            session.summary = ""
            self.save(session)
            return session

        transcript = "\n".join(f"{turn.role}: {turn.content}" for turn in session.turns)
        session.summary = self.llm_provider.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "请把当前会话总结成一段简洁背景，保留用户的核心困惑、反复出现的主题和下一步值得继续追问的线索。"
                    ),
                },
                {"role": "user", "content": transcript},
            ],
            temperature=0.2,
            max_tokens=280,
        ).strip()
        session.summary_turn_count = len(session.turns)
        self.save(session)
        return session
