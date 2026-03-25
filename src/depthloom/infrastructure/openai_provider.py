from __future__ import annotations

import os
from typing import Any

import requests


class MissingProviderConfigurationError(RuntimeError):
    pass


def _normalize_base_url(base_url: str) -> str:
    return base_url.rstrip("/")


def _content_text(message: Any) -> str:
    if isinstance(message, str):
        return message
    if isinstance(message, list):
        texts: list[str] = []
        for item in message:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(str(item.get("text", "")))
        return "\n".join(part for part in texts if part)
    return str(message)


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        chat_model: str,
        embedding_model: str,
        timeout_seconds: int = 120,
    ) -> None:
        self.api_key = api_key
        self.base_url = _normalize_base_url(base_url)
        self.chat_model = chat_model
        self.embedding_model = embedding_model
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_runtime_config(cls, config: dict[str, Any]) -> "OpenAICompatibleProvider":
        provider = config["provider"]
        api_key = os.getenv(provider["api_key_env"])
        if not api_key:
            raise MissingProviderConfigurationError(f"Missing {provider['api_key_env']}.")

        base_url = os.getenv(provider["base_url_env"], provider["default_base_url"])
        chat_model = os.getenv(provider["chat_model_env"], provider["default_chat_model"])
        embedding_model = os.getenv(provider["embedding_model_env"], provider["default_embedding_model"])
        return cls(
            api_key=api_key,
            base_url=base_url,
            chat_model=chat_model,
            embedding_model=embedding_model,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _request(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = requests.post(
            f"{self.base_url}{path}",
            headers=self._headers(),
            json=payload,
            timeout=self.timeout_seconds,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"{response.status_code} {response.text}")
        return response.json()

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.5,
        max_tokens: int = 800,
    ) -> str:
        payload = {
            "model": self.chat_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        data = self._request("/chat/completions", payload)
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("No choices returned from chat completion.")
        message = choices[0].get("message", {})
        return _content_text(message.get("content", ""))

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = {
            "model": self.embedding_model,
            "input": texts,
        }
        data = self._request("/embeddings", payload)
        rows = data.get("data") or []
        if not rows:
            raise RuntimeError("No embeddings returned.")
        return [list(item["embedding"]) for item in sorted(rows, key=lambda row: row["index"])]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]
