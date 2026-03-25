from __future__ import annotations

from typing import Any

from depthloom.application.safety_service import SafetyService
from depthloom.config import runtime_config
from depthloom.domain import ChatMode, ChatRequest, ChatResponse, ConversationTurn, RetrievalQuery, RetrievalResult

FACTUAL_HINTS = [
    "哪本",
    "出处",
    "引用",
    "资料",
    "亚隆怎么说",
    "亚隆会怎么理解",
    "亚隆怎么看",
    "他说过",
    "是什么",
    "是否",
    "真的吗",
    "书里",
]
REFLECTIVE_HINTS = [
    "我觉得",
    "我总是",
    "我害怕",
    "我不知道",
    "我最近",
    "我一直",
    "孤独",
    "痛苦",
]


class ChatService:
    def __init__(
        self,
        *,
        llm_provider: Any,
        retrieval_service: Any,
        session_service: Any,
        safety_service: SafetyService,
    ) -> None:
        self.llm_provider = llm_provider
        self.retrieval_service = retrieval_service
        self.session_service = session_service
        self.safety_service = safety_service

    def respond(self, request: ChatRequest, persona_spec: dict[str, Any]) -> ChatResponse:
        session = self.session_service.load(request.session_id, request.persona_id)
        user_turn = ConversationTurn(role="user", content=request.message)

        safety = self.safety_service.classify(request.message)
        if safety is not None:
            answer = self.safety_service.safe_response(safety, persona_spec)
            response = ChatResponse(
                answer=self.safety_service.postcheck(answer, mode=ChatMode.SAFETY, persona_spec=persona_spec),
                citations=[],
                safety_flags=safety.flags,
                mode=ChatMode.SAFETY,
                used_sources=[],
                session_id=request.session_id,
            )
        else:
            mode = self.route_mode(request.message)
            retrieval = self.retrieval_service.retrieve(
                RetrievalQuery(persona_id=request.persona_id, message=request.message, mode=mode),
                persona_spec,
            )
            answer = self.generate_answer(
                request=request,
                persona_spec=persona_spec,
                session=session,
                mode=mode,
                retrieval=retrieval,
            )
            answer = self.safety_service.postcheck(answer, mode=mode, persona_spec=persona_spec)
            response = ChatResponse(
                answer=answer,
                citations=retrieval.citations() if mode in {ChatMode.FACTUAL, ChatMode.MIXED} else [],
                safety_flags=[],
                mode=mode,
                used_sources=retrieval.used_sources(),
                session_id=request.session_id,
            )

        self.session_service.add_turn(session, user_turn)
        self.session_service.add_turn(
            session,
            ConversationTurn(
                role="assistant",
                content=response.answer,
                mode=response.mode.value,
                citations=[item.to_dict() for item in response.citations],
                used_sources=list(response.used_sources),
                safety_flags=list(response.safety_flags),
            ),
        )
        self.session_service.maybe_summarize(session, persona_spec)
        return response

    def summarize_session(self, session_id: str, persona_id: str) -> Any:
        session = self.session_service.load(session_id, persona_id)
        return self.session_service.summarize_now(session)

    def route_mode(self, message: str) -> ChatMode:
        factual = any(marker in message for marker in FACTUAL_HINTS)
        reflective = any(marker in message for marker in REFLECTIVE_HINTS)
        if factual and reflective:
            return ChatMode.MIXED
        if factual:
            return ChatMode.FACTUAL
        return ChatMode.REFLECTIVE

    def generate_answer(
        self,
        *,
        request: ChatRequest,
        persona_spec: dict[str, Any],
        session: Any,
        mode: ChatMode,
        retrieval: RetrievalResult,
    ) -> str:
        citation_policy = persona_spec.get("citation_policy") or {}
        fallback = citation_policy.get("fallback_when_missing_evidence", "资料不足，无法确认。")
        if mode == ChatMode.FACTUAL and not retrieval.evidence:
            return fallback

        messages = [
            {"role": "system", "content": self._system_prompt(persona_spec, mode)},
            *self.session_service.context_messages(session, persona_spec),
        ]
        retrieval_context = self._retrieval_context(retrieval)
        if retrieval_context:
            messages.append({"role": "system", "content": retrieval_context})
        messages.append({"role": "user", "content": request.message})
        answer = self.llm_provider.chat(
            messages,
            temperature=0.55 if mode != ChatMode.FACTUAL else 0.25,
            max_tokens=900,
        ).strip()
        return self._postprocess_answer(answer, mode=mode, retrieval=retrieval, persona_spec=persona_spec)

    def _system_prompt(self, persona_spec: dict[str, Any], mode: ChatMode) -> str:
        style_card = persona_spec.get("style_card") or {}
        preferred_moves = "\n".join(f"- {item}" for item in style_card.get("preferred_moves") or [])
        avoid_moves = "\n".join(f"- {item}" for item in style_card.get("avoid") or [])
        answer_prompt = persona_spec.get("prompt_blocks", {}).get("answer_generation", "")
        mode_instructions = {
            ChatMode.REFLECTIVE: (
                "当前模式是 reflective。"
                "优先贴近用户此刻的经验与关系感受，允许轻微借助主题卡，但不要把回答做成文献综述。"
                "除非非常必要，不要堆叠显式引用。"
            ),
            ChatMode.FACTUAL: (
                "当前模式是 factual。"
                "只根据提供的证据块回答，事实型陈述必须使用 [CITATION_LABEL]。"
                "如果证据不够，请明确回答“资料不足，无法确认”。"
            ),
            ChatMode.MIXED: (
                "当前模式是 mixed。"
                "先回应用户的处境，再谨慎接入提供的证据。"
                "如果使用证据，请保留 [CITATION_LABEL]。"
            ),
            ChatMode.SAFETY: "当前模式是 safety。请直接输出安全回应。",
        }
        return "\n\n".join(
            part
            for part in [
                "你是一个默认以亚隆取向工作的存在主义对话伙伴。",
                "你不是欧文·亚隆本人，不得声称自己就是他，也不能替代现实中的心理咨询、医疗或危机支持。",
                "请优先使用与用户相同的语言回答。",
                answer_prompt.strip(),
                "风格偏好：",
                preferred_moves,
                "避免：",
                avoid_moves,
                mode_instructions[mode],
            ]
            if part
        )

    def _retrieval_context(self, retrieval: RetrievalResult) -> str:
        parts: list[str] = []
        if retrieval.themes:
            theme_lines = []
            for index, theme in enumerate(retrieval.themes, start=1):
                theme_lines.append(f"{index}. {theme.title}\n{theme.text}")
            parts.append("可用主题卡：\n" + "\n\n".join(theme_lines))
        if retrieval.evidence:
            evidence_lines = []
            for index, evidence in enumerate(retrieval.evidence, start=1):
                label = evidence.citation_label or evidence.document_name
                evidence_lines.append(f"{index}. [{label}] {evidence.text}")
            parts.append("可用证据块：\n" + "\n\n".join(evidence_lines))
        return "\n\n".join(parts)

    def _postprocess_answer(
        self,
        answer: str,
        *,
        mode: ChatMode,
        retrieval: RetrievalResult,
        persona_spec: dict[str, Any],
    ) -> str:
        cleaned = answer.strip()
        config = runtime_config(persona_spec)["response"]
        labels = [citation.label for citation in retrieval.citations()]
        if mode == ChatMode.FACTUAL and not labels:
            return persona_spec.get("citation_policy", {}).get("fallback_when_missing_evidence", "资料不足，无法确认。")
        if mode in {ChatMode.FACTUAL, ChatMode.MIXED}:
            should_append = (
                config["append_citations_in_factual"] if mode == ChatMode.FACTUAL else config["append_citations_in_mixed"]
            )
            if should_append and labels:
                existing = all(f"[{label}]" in cleaned for label in labels[: min(len(labels), 2)])
                if not existing:
                    cleaned += "\n\n参考：" + " ".join(f"[{label}]" for label in labels[:3])
        return cleaned
