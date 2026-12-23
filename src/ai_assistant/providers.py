"""Configurable AI provider interface with offline deterministic fallback and mock provider.

Never hardcodes API keys, never logs credentials, and never disguises offline fallback
output as LLM-generated prose.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class ProviderResult:
    narrative: str
    provider_id: str
    provider_label: str
    is_external_llm: bool
    used_fallback: bool = False
    fallback_reason: str | None = None


class AIProvider(ABC):
    provider_id: str
    provider_label: str
    is_external_llm: bool

    @abstractmethod
    def generate(
        self,
        *,
        system_prompt: str,
        user_question: str,
        deterministic_summary: str,
        facts: dict[str, Any],
    ) -> ProviderResult:
        """Return grounded narrative prose for the supplied deterministic facts."""


class OfflineDeterministicProvider(AIProvider):
    """Zero-cost, deterministic offline narrative provider (never claims to be an LLM)."""

    provider_id = "offline_deterministic"
    provider_label = "Offline Deterministic (No External LLM)"
    is_external_llm = False

    def generate(
        self,
        *,
        system_prompt: str,  # noqa: ARG002
        user_question: str,  # noqa: ARG002
        deterministic_summary: str,
        facts: dict[str, Any],  # noqa: ARG002
    ) -> ProviderResult:
        return ProviderResult(
            narrative=deterministic_summary,
            provider_id=self.provider_id,
            provider_label=self.provider_label,
            is_external_llm=False,
            used_fallback=False,
        )


class MockLLMProvider(AIProvider):
    """Deterministic mock provider exclusively for automated testing and evaluation."""

    provider_id = "mock_llm"
    provider_label = "Mock LLM (Testing Only)"
    is_external_llm = True

    def __init__(
        self,
        *,
        response_text: str | None = None,
        raise_error: Exception | None = None,
        malformed_response: bool = False,
    ) -> None:
        self._response_text = response_text
        self._raise_error = raise_error
        self._malformed_response = malformed_response

    def generate(
        self,
        *,
        system_prompt: str,  # noqa: ARG002
        user_question: str,  # noqa: ARG002
        deterministic_summary: str,
        facts: dict[str, Any],  # noqa: ARG002
    ) -> ProviderResult:
        if self._raise_error is not None:
            raise self._raise_error
        if self._malformed_response:
            raise ValueError("Malformed response payload from mock LLM provider")
        text = self._response_text if self._response_text is not None else deterministic_summary
        return ProviderResult(
            narrative=text,
            provider_id=self.provider_id,
            provider_label=self.provider_label,
            is_external_llm=True,
            used_fallback=False,
        )


class OpenAICompatibleProvider(AIProvider):
    """Optional external LLM provider using environment-based credentials only.

    Receives strictly pre-aggregated facts — never raw borrower data or credentials.
    """

    provider_id = "openai_compatible"
    is_external_llm = True

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 12.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("AI_API_KEY is required for OpenAICompatibleProvider")
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = max(1.0, min(float(timeout_seconds), 30.0))
        self.provider_label = f"External LLM ({self._model})"

    def generate(
        self,
        *,
        system_prompt: str,
        user_question: str,
        deterministic_summary: str,
        facts: dict[str, Any],
    ) -> ProviderResult:
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "temperature": 0.0,
            "max_tokens": 500,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"Question: {user_question}\n\n"
                        f"Verified aggregate facts (do not invent any number outside these facts):\n{facts}\n\n"
                        f"Baseline deterministic summary:\n{deterministic_summary}"
                    ),
                },
            ],
        }
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty content returned by LLM provider")
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Malformed response schema from LLM provider") from exc
        return ProviderResult(
            narrative=content.strip(),
            provider_id=self.provider_id,
            provider_label=self.provider_label,
            is_external_llm=True,
            used_fallback=False,
        )


def get_default_provider() -> AIProvider:
    """Resolve active provider from environment; defaults safely to offline deterministic."""
    mode = os.getenv("AI_PROVIDER", "offline").strip().lower()
    if mode in ("", "offline", "deterministic"):
        return OfflineDeterministicProvider()
    if mode in ("openai", "openai_compatible", "external"):
        api_key = os.getenv("AI_API_KEY", "").strip()
        if not api_key:
            return OfflineDeterministicProvider()
        return OpenAICompatibleProvider(
            api_key=api_key,
            base_url=os.getenv("AI_API_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("AI_MODEL", "gpt-4o-mini"),
            timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "12.0")),
        )
    return OfflineDeterministicProvider()


def generate_with_fallback(
    provider: AIProvider,
    *,
    system_prompt: str,
    user_question: str,
    deterministic_summary: str,
    facts: dict[str, Any],
) -> ProviderResult:
    """Call configured provider; gracefully fall back to explicit offline deterministic on failure."""
    if not provider.is_external_llm:
        return provider.generate(
            system_prompt=system_prompt,
            user_question=user_question,
            deterministic_summary=deterministic_summary,
            facts=facts,
        )
    try:
        return provider.generate(
            system_prompt=system_prompt,
            user_question=user_question,
            deterministic_summary=deterministic_summary,
            facts=facts,
        )
    except Exception as exc:
        offline = OfflineDeterministicProvider()
        reason = f"External provider unavailable ({type(exc).__name__}); returned verified offline deterministic answer."
        return ProviderResult(
            narrative=deterministic_summary,
            provider_id=offline.provider_id,
            provider_label=f"{offline.provider_label} [Fallback]",
            is_external_llm=False,
            used_fallback=True,
            fallback_reason=reason,
        )
