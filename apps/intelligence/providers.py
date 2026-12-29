"""Provider adapters for external LLMs."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import requests
from django.conf import settings

logger = logging.getLogger("devinsight.intelligence")


class ProviderError(Exception):
    """Provider call failed (timeout, HTTP error, malformed response)."""


class ProviderNotConfigured(ProviderError):
    """No usable provider is configured."""


@dataclass
class ProviderInfo:
    name: str
    model: str
    configured: bool
    note: str = ""


class BaseProvider:
    name = "base"
    model = ""

    @property
    def is_configured(self) -> bool:
        return False

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name=self.name,
            model=self.model,
            configured=self.is_configured,
            note="" if self.is_configured else "No LLM provider configured.",
        )

    def chat(self, system: str, user: str, *, temperature: float | None = None,
             max_tokens: int | None = None) -> str:
        raise ProviderNotConfigured("No LLM provider configured.")


class DisabledProvider(BaseProvider):
    """Deterministic mode: agents must not pretend an AI answer exists."""

    name = "disabled"
    model = ""

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            name=self.name,
            model=self.model,
            configured=False,
            note=(
                "No LLM provider configured; deterministic analysis only. "
                "Repository content stays on this machine and is never sent "
                "to an external AI service."
            ),
        )

    def chat(self, system: str, user: str, **kwargs) -> str:
        raise ProviderNotConfigured(
            "LLM_PROVIDER is not configured; deterministic analysis is used "
            "instead."
        )


class OpenAICompatibleProvider(BaseProvider):
    """Chat completions over an OpenAI-compatible HTTPS endpoint."""

    name = "openai-compatible"

    def __init__(self):
        self.model = settings.LLM_MODEL
        self.base_url = (settings.LLM_BASE_URL or "").rstrip("/")
        self.api_key = settings.LLM_API_KEY
        self.timeout = settings.LLM_TIMEOUT
        self.max_retries = settings.LLM_MAX_RETRIES
        self.temperature = settings.LLM_TEMPERATURE
        self.max_tokens = settings.LLM_MAX_TOKENS

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    def info(self) -> ProviderInfo:
        if not self.is_configured:
            return super().info()
        return ProviderInfo(
            name=self.name,
            model=self.model,
            configured=True,
            note=(
                "External LLM enabled: retrieved code excerpts (bounded by "
                "LLM_EVIDENCE_CHAR_BUDGET) and recorded memory decisions "
                "are sent to the configured endpoint (LLM_BASE_URL) before "
                "generating a response. Nothing is sent when no provider "
                "is configured."
            ),
        )

    def chat(self, system: str, user: str, *, temperature: float | None = None,
             max_tokens: int | None = None) -> str:
        if not self.is_configured:
            raise ProviderNotConfigured(
                "LLM_BASE_URL/LLM_API_KEY are not set."
            )
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": max_tokens or self.max_tokens,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_error = "unknown error"
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    url, json=payload, headers=headers, timeout=self.timeout
                )
            except requests.Timeout as exc:
                last_error = f"timeout after {self.timeout}s"
                logger.warning("LLM timeout (attempt %s)", attempt + 1)
            except requests.RequestException as exc:
                last_error = f"connection error: {type(exc).__name__}"
                logger.warning("LLM connection error: %s", type(exc).__name__)
            else:
                if response.status_code == 200:
                    try:
                        data = response.json()
                        content = data["choices"][0]["message"]["content"]
                    except (ValueError, KeyError, IndexError, TypeError) as exc:
                        raise ProviderError(
                            "Provider returned a malformed response."
                        ) from exc
                    if not isinstance(content, str) or not content.strip():
                        raise ProviderError("Provider returned empty content.")
                    return content
                if response.status_code in (401, 403):
                    raise ProviderError(
                        "Provider rejected the API key (HTTP "
                        f"{response.status_code})."
                    )
                if response.status_code == 429:
                    last_error = "rate limited by provider (HTTP 429)"
                else:
                    last_error = f"HTTP {response.status_code}"
                    if 400 <= response.status_code < 500:
                        break  # client errors are not retryable
            if attempt < self.max_retries:
                time.sleep(1.5 * (attempt + 1))
        raise ProviderError(f"LLM request failed: {last_error}.")


def get_provider() -> BaseProvider:
    """Factory reading environment-backed settings."""
    provider = (settings.LLM_PROVIDER or "disabled").lower()
    if provider in ("openai", "openai-compatible", "openai_compatible"):
        instance = OpenAICompatibleProvider()
        if instance.is_configured:
            return instance
        logger.info("LLM provider selected but not configured; using disabled mode.")
        return DisabledProvider()
    return DisabledProvider()
