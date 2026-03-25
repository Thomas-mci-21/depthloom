from __future__ import annotations

import json
from pathlib import Path

from depthloom.domain import SessionState
from depthloom.utils import ensure_dir, write_jsonl


class FileSessionStore:
    def __init__(self, root: Path) -> None:
        self.root = ensure_dir(root)

    def _session_dir(self, persona_id: str, session_id: str) -> Path:
        return ensure_dir(self.root / persona_id / session_id)

    def session_paths(self, persona_id: str, session_id: str) -> dict[str, Path]:
        session_dir = self._session_dir(persona_id, session_id)
        return {
            "dir": session_dir,
            "session": session_dir / "session.json",
            "transcript": session_dir / "transcript.jsonl",
        }

    def load(self, session_id: str, persona_id: str) -> SessionState:
        paths = self.session_paths(persona_id, session_id)
        if not paths["session"].exists():
            return SessionState(session_id=session_id, persona_id=persona_id)
        data = json.loads(paths["session"].read_text(encoding="utf-8"))
        return SessionState.from_dict(data)

    def save(self, session: SessionState) -> dict[str, Path]:
        paths = self.session_paths(session.persona_id, session.session_id)
        paths["session"].write_text(
            json.dumps(session.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        write_jsonl(paths["transcript"], [turn.to_dict() for turn in session.turns])
        return paths
