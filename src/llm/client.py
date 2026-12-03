"""Groq chat client (OpenAI-compatible API) with timeout and retry policy."""

from __future__ import annotations

import logging
import time
from typing import Any, Protocol

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from src.config import DEFAULT_GROQ_BASE_URL, DEFAULT_GROQ_MODEL, Settings, get_settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 2
_AUTH_STATUSES = frozenset({401, 403})


class LLMError(RuntimeError):
    """Base error for recommendation LLM failures."""


class LLMAuthError(LLMError):
    """Missing or rejected API credentials. Do not retry."""


class LLMResponseError(LLMError):
    """Transport or provider failure after retries are exhausted."""


class ChatClient(Protocol):
    """Minimal surface used by the ranker (real Groq client or a test double)."""

    def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str: ...


class GroqClient:
    """Thin wrapper around Groq's OpenAI-compatible chat completions endpoint."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
        settings: Settings | None = None,
        openai_client: Any | None = None,
    ) -> None:
        cfg = settings or get_settings()
        key = (api_key if api_key is not None else cfg.groq_api_key).strip()
        if not key:
            raise LLMAuthError(
                "GROQ_API_KEY is not set. Copy .env.example to .env and add a Groq key."
            )
        self.model = (model or cfg.groq_model or DEFAULT_GROQ_MODEL).strip()
        self.timeout_seconds = (
            DEFAULT_TIMEOUT_SECONDS if timeout_seconds is None else float(timeout_seconds)
        )
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")
        retries = DEFAULT_MAX_RETRIES if max_retries is None else int(max_retries)
        if retries < 0:
            raise ValueError("max_retries must be >= 0.")
        self.max_retries = retries
        self._client = openai_client or OpenAI(
            api_key=key,
            base_url=(base_url or cfg.groq_base_url or DEFAULT_GROQ_BASE_URL).rstrip("/"),
            timeout=self.timeout_seconds,
            max_retries=0,
        )

    def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        """Return the assistant text for a chat completion request."""
        if not messages:
            raise ValueError("messages must not be empty.")
        attempt = 0
        while True:
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )
            except LLMAuthError:
                raise
            except Exception as exc:  # noqa: BLE001 — classified below
                self._raise_or_retry(exc, attempt)
                attempt += 1
                continue

            content = _message_content(response)
            if not content:
                raise LLMResponseError("Groq returned an empty chat completion.")
            return content

    def _raise_or_retry(self, exc: BaseException, attempt: int) -> None:
        if isinstance(exc, APIStatusError) and exc.status_code in _AUTH_STATUSES:
            raise LLMAuthError(
                f"Groq rejected the API key (HTTP {exc.status_code}). Check GROQ_API_KEY."
            ) from exc

        retryable = isinstance(
            exc,
            (APITimeoutError, APIConnectionError, RateLimitError),
        ) or (
            isinstance(exc, APIStatusError) and exc.status_code in {408, 429, 500, 502, 503, 504}
        )
        if retryable and attempt < self.max_retries:
            delay = min(2**attempt, 8)
            logger.warning(
                "Groq call failed (%s); retry %s/%s in %ss",
                type(exc).__name__,
                attempt + 1,
                self.max_retries,
                delay,
            )
            time.sleep(delay)
            return

        if isinstance(exc, APITimeoutError):
            raise LLMResponseError("Groq request timed out.") from exc
        if isinstance(exc, RateLimitError):
            raise LLMResponseError("Groq rate limit exceeded.") from exc
        if isinstance(exc, APIConnectionError):
            raise LLMResponseError("Could not reach Groq.") from exc
        if isinstance(exc, APIStatusError):
            raise LLMResponseError(
                f"Groq API error HTTP {exc.status_code}: {_short_message(exc)}"
            ) from exc
        raise LLMResponseError(f"Groq request failed: {exc}") from exc


def _message_content(response: Any) -> str:
    try:
        choice = response.choices[0]
        content = choice.message.content
    except (AttributeError, IndexError, TypeError) as exc:
        raise LLMResponseError("Groq response was missing chat content.") from exc
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    return str(content).strip()


def _short_message(exc: APIStatusError) -> str:
    text = str(exc)
    return text if len(text) <= 200 else text[:197] + "..."
