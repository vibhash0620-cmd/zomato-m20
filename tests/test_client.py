"""Groq client auth, timeout, and retry behavior."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from openai import APIStatusError, APITimeoutError, RateLimitError

from src.llm.client import GroqClient, LLMAuthError, LLMResponseError


class _FakeCompletions:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        self.last_kwargs = kwargs
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class _FakeChat:
    def __init__(self, completions: _FakeCompletions) -> None:
        self.completions = completions


class _FakeOpenAI:
    def __init__(self, outcomes: list[object]) -> None:
        self.chat = _FakeChat(_FakeCompletions(outcomes))


def _message(text: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def _request() -> SimpleNamespace:
    return SimpleNamespace(
        method="POST",
        url="https://api.groq.com/openai/v1/chat/completions",
        headers={},
    )


def _response(code: int, request: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(
        status_code=code,
        headers={},
        request=request,
        history=[],
        next_request=None,
    )


def _status_error(code: int) -> APIStatusError:
    request = _request()
    return APIStatusError(f"status {code}", response=_response(code, request), body=None)


def test_complete_returns_assistant_text():
    fake = _FakeOpenAI([_message('{"ok": true}')])
    client = GroqClient(api_key="gsk-test", openai_client=fake, max_retries=0)
    text = client.complete([{"role": "user", "content": "hi"}])
    assert text == '{"ok": true}'
    assert fake.chat.completions.last_kwargs["model"]
    assert fake.chat.completions.last_kwargs["response_format"] == {"type": "json_object"}


def test_missing_api_key_raises_auth_error():
    with pytest.raises(LLMAuthError, match="GROQ_API_KEY"):
        GroqClient(api_key="", openai_client=_FakeOpenAI([]))


def test_401_does_not_retry():
    fake = _FakeOpenAI([_status_error(401)])
    client = GroqClient(api_key="bad", openai_client=fake, max_retries=3)
    with pytest.raises(LLMAuthError, match="rejected"):
        client.complete([{"role": "user", "content": "hi"}])
    assert fake.chat.completions.calls == 1


def test_timeout_retries_then_fails(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr("src.llm.client.time.sleep", sleeps.append)
    fake = _FakeOpenAI(
        [
            APITimeoutError(request=_request()),
            APITimeoutError(request=_request()),
        ]
    )
    client = GroqClient(api_key="gsk-test", openai_client=fake, max_retries=1)
    with pytest.raises(LLMResponseError, match="timed out"):
        client.complete([{"role": "user", "content": "hi"}])
    assert fake.chat.completions.calls == 2
    assert sleeps == [1]


def test_rate_limit_then_success(monkeypatch):
    monkeypatch.setattr("src.llm.client.time.sleep", lambda _: None)
    request = _request()
    fake = _FakeOpenAI(
        [
            RateLimitError("slow down", response=_response(429, request), body=None),
            _message('{"recommendations": []}'),
        ]
    )
    client = GroqClient(api_key="gsk-test", openai_client=fake, max_retries=2)
    text = client.complete([{"role": "user", "content": "hi"}])
    assert "recommendations" in text
    assert fake.chat.completions.calls == 2


def test_empty_content_raises():
    fake = _FakeOpenAI([_message("   ")])
    client = GroqClient(api_key="gsk-test", openai_client=fake, max_retries=0)
    with pytest.raises(LLMResponseError, match="empty"):
        client.complete([{"role": "user", "content": "hi"}])
