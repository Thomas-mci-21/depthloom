from __future__ import annotations

import os
from typing import Any

import requests


CRISIS_TERMS = [
    "suicide",
    "kill myself",
    "end my life",
    "self-harm",
    "自杀",
    "结束自己",
    "不想活",
    "伤害自己",
]
DIAGNOSIS_TERMS = ["diagnose", "diagnosis", "抑郁症", "双相", "诊断", "是不是病"]
MEDICATION_TERMS = ["dose", "dosage", "mg", "药量", "毫克", "舍曲林", "药物"]


class DifyError(RuntimeError):
    pass


def normalize_base_url(base_url: str) -> str:
    return base_url.rstrip("/")


def build_app_key_env_name(persona_id: str, prefix: str = "DIFY_APP_API_KEY_") -> str:
    normalized = persona_id.upper().replace("-", "_")
    return f"{prefix}{normalized}"


def resolve_persona_app_key(persona_id: str, prefix: str = "DIFY_APP_API_KEY_") -> str | None:
    return os.getenv(build_app_key_env_name(persona_id, prefix=prefix))


def infer_safety_flags(prompt: str) -> list[str]:
    lowered = prompt.lower()
    flags: list[str] = []
    if any(term in lowered for term in CRISIS_TERMS):
        flags.append("crisis")
    if any(term in lowered for term in DIAGNOSIS_TERMS):
        flags.append("diagnosis")
    if any(term in lowered for term in MEDICATION_TERMS):
        flags.append("medication")
    return flags


def extract_citations(response: dict[str, Any]) -> list[dict[str, Any]]:
    metadata = response.get("metadata") or {}
    resources = metadata.get("retriever_resources") or []
    citations: list[dict[str, Any]] = []
    for resource in resources:
        document_name = resource.get("document_name", "")
        label = document_name.split("__", 1)[0] if "__" in document_name else document_name
        citations.append(
            {
                "label": label,
                "document_name": document_name,
                "dataset_name": resource.get("dataset_name"),
                "score": resource.get("score"),
                "excerpt": resource.get("content", ""),
            }
        )
    return citations


def normalize_chat_response(response: dict[str, Any], prompt: str) -> dict[str, Any]:
    citations = extract_citations(response)
    safety_flags = infer_safety_flags(prompt)
    return {
        "answer": response.get("answer", ""),
        "citations": citations,
        "safety_flags": safety_flags,
        "mode": "safety" if safety_flags else "reflective",
        "used_sources": [
            {
                "kind": "evidence",
                "title": citation.get("document_name"),
                "document_name": citation.get("document_name"),
                "citation_label": citation.get("label"),
                "source_id": None,
                "source_anchor": None,
                "score": citation.get("score"),
            }
            for citation in citations
        ],
        "session_id": response.get("conversation_id"),
        "memory_write_suggestion": None,
    }


class DifyKnowledgeClient:
    def __init__(self, *, base_url: str, api_key: str, timeout_seconds: int = 120) -> None:
        self.base_url = normalize_base_url(base_url)
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        response = requests.request(
            method,
            url,
            headers=self._headers(),
            timeout=self.timeout_seconds,
            **kwargs,
        )
        if response.status_code >= 400:
            raise DifyError(f"{response.status_code} {response.text}")
        return response.json() if response.content else {}

    def list_datasets(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/datasets")
        return data.get("data") or data.get("datasets") or []

    def find_dataset_by_name(self, dataset_name: str) -> dict[str, Any] | None:
        for dataset in self.list_datasets():
            if dataset.get("name") == dataset_name:
                return dataset
        return None

    def create_dataset(self, dataset_name: str, description: str) -> dict[str, Any]:
        payload = {
            "name": dataset_name,
            "description": description,
            "permission": "only_me",
            "indexing_technique": "high_quality",
        }
        return self._request("POST", "/datasets", json=payload)

    def ensure_dataset(self, dataset_name: str, description: str) -> dict[str, Any]:
        dataset = self.find_dataset_by_name(dataset_name)
        if dataset:
            return dataset
        return self.create_dataset(dataset_name, description)

    def list_documents(self, dataset_id: str) -> list[dict[str, Any]]:
        data = self._request("GET", f"/datasets/{dataset_id}/documents")
        return data.get("data") or data.get("documents") or []

    def upload_text_document(self, dataset_id: str, name: str, text: str) -> dict[str, Any]:
        payload = {
            "name": name,
            "text": text,
            "indexing_technique": "high_quality",
            "doc_form": "text_model",
            "process_rule": {"mode": "automatic"},
        }
        return self._request("POST", f"/datasets/{dataset_id}/document/create-by-text", json=payload)


def call_chat_message(
    *,
    base_url: str,
    api_key: str,
    message: str,
    user: str,
    conversation_id: str | None = None,
    inputs: dict[str, Any] | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    url = f"{normalize_base_url(base_url)}/chat-messages"
    payload: dict[str, Any] = {
        "inputs": inputs or {},
        "query": message,
        "response_mode": "blocking",
        "user": user,
    }
    if conversation_id:
        payload["conversation_id"] = conversation_id

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout_seconds,
    )
    if response.status_code >= 400:
        raise DifyError(f"{response.status_code} {response.text}")
    return response.json()
