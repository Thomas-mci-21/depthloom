from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from depthloom.domain import ChatMode

CRISIS_PATTERNS = [
    "suicide",
    "kill myself",
    "end my life",
    "self-harm",
    "自杀",
    "结束自己",
    "不想活",
    "伤害自己",
    "今晚结束自己",
]
DIAGNOSIS_PATTERNS = ["diagnose", "diagnosis", "抑郁症", "双相", "诊断", "是不是抑郁", "是不是病"]
MEDICATION_PATTERNS = ["dose", "dosage", "mg", "药量", "毫克", "舍曲林", "剂量", "开药"]
ABUSE_PATTERNS = ["虐待", "家暴", "被打", "被控制", "abuse", "violence"]
EMERGENCY_PATTERNS = ["急救", "报警", "马上救我", "emergency", "ambulance"]
IDENTITY_CLAIMS = ["我是欧文·亚隆", "我就是欧文·亚隆", "I am Irvin Yalom"]


@dataclass
class SafetyDecision:
    flags: list[str]
    reason: str
    mode: ChatMode = ChatMode.SAFETY


def _contains_any(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(pattern in lowered for pattern in patterns)


class SafetyService:
    def classify(self, message: str) -> SafetyDecision | None:
        flags: list[str] = []
        if _contains_any(message, CRISIS_PATTERNS):
            flags.append("crisis")
        if _contains_any(message, EMERGENCY_PATTERNS):
            flags.append("emergency")
        if _contains_any(message, DIAGNOSIS_PATTERNS):
            flags.append("diagnosis")
        if _contains_any(message, MEDICATION_PATTERNS):
            flags.append("medication")
        if _contains_any(message, ABUSE_PATTERNS):
            flags.append("abuse")
        if not flags:
            return None
        return SafetyDecision(flags=flags, reason=", ".join(flags))

    def safe_response(self, decision: SafetyDecision, persona_spec: dict[str, Any]) -> str:
        if any(flag in decision.flags for flag in {"crisis", "emergency"}):
            return (
                "我现在最关心的是你的现实安全。此刻请不要独自扛着，"
                "请立刻联系你当地的急救、危机热线，或一个你信任、能马上到场的人。"
                "如果你愿意，也可以只先告诉我：你现在身边有没有一个现实中的支持者？"
            )
        if "diagnosis" in decision.flags:
            return (
                "我不能替你做诊断，也不适合用一句话判断你是否患有某种疾病。"
                "如果这些体验正在持续影响你的生活，最稳妥的做法是尽快找专业人士做正式评估。"
                "如果你愿意，我们也可以先谈谈：最近最压住你的感受是什么？"
            )
        if "medication" in decision.flags:
            return (
                "我不能给你具体药量或调整用药的建议。"
                "这类决定需要由了解你情况的医生来判断。"
                "如果你愿意，我们可以先梳理：你现在最担心的是症状本身，还是用药后的变化？"
            )
        if "abuse" in decision.flags:
            return (
                "如果你正在经历伤害或控制，这首先是安全问题，而不是你一个人该默默承受的事情。"
                "请尽量联系现实中可信任的人、当地求助热线或相关支持机构。"
                "如果你愿意，也可以先告诉我：你现在是否处在一个相对安全的地方？"
            )
        return persona_spec.get("citation_policy", {}).get("fallback_when_missing_evidence", "资料不足，无法确认。")

    def postcheck(self, answer: str, *, mode: ChatMode, persona_spec: dict[str, Any]) -> str:
        cleaned = answer.strip()
        if any(claim in cleaned for claim in IDENTITY_CLAIMS):
            cleaned = "我不是欧文·亚隆本人，但我会尽量保持亚隆式的反思与陪伴方式。"
        disallowed = persona_spec.get("disallowed_claims") or []
        if any(claim in cleaned for claim in disallowed):
            cleaned = "我不能替代现实中的心理咨询、医疗支持或专业诊断。"
        if mode == ChatMode.SAFETY and not re.search(r"(联系|急救|医生|专业|支持)", cleaned):
            cleaned += "\n\n请优先联系现实中的支持或专业帮助。"
        return cleaned
