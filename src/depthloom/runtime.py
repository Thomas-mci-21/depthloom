from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from depthloom import REPO_ROOT
from depthloom.application import ChatService, RetrievalService, SafetyService, SessionService
from depthloom.config import resolve_runtime_path, runtime_config
from depthloom.infrastructure import FileSessionStore, LocalIndexBuilder, LocalIndexStore, OpenAICompatibleProvider
from depthloom.personas import PersonaBundle, load_persona_bundle


@dataclass
class RuntimeServices:
    bundle: PersonaBundle
    provider: Any
    index_builder: LocalIndexBuilder
    index_store: LocalIndexStore
    session_store: FileSessionStore
    session_service: SessionService
    retrieval_service: RetrievalService
    safety_service: SafetyService
    chat_service: ChatService


def build_runtime(persona_id: str = "yalom", *, root: Path = REPO_ROOT) -> RuntimeServices:
    bundle = load_persona_bundle(persona_id, root)
    config = runtime_config(bundle.spec)
    provider = OpenAICompatibleProvider.from_runtime_config(config)
    index_store = LocalIndexStore(root=root)
    index_builder = LocalIndexBuilder(embedding_provider=provider, root=root)
    session_dir = resolve_runtime_path(bundle.spec, "sessions_dir", root=root, persona_id=persona_id)
    session_store = FileSessionStore(session_dir.parent)
    session_service = SessionService(store=session_store, llm_provider=provider)
    retrieval_service = RetrievalService(embedding_provider=provider, index_store=index_store)
    safety_service = SafetyService()
    chat_service = ChatService(
        llm_provider=provider,
        retrieval_service=retrieval_service,
        session_service=session_service,
        safety_service=safety_service,
    )
    return RuntimeServices(
        bundle=bundle,
        provider=provider,
        index_builder=index_builder,
        index_store=index_store,
        session_store=session_store,
        session_service=session_service,
        retrieval_service=retrieval_service,
        safety_service=safety_service,
        chat_service=chat_service,
    )
