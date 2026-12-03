"""Ranker end-to-end path with mocked Groq responses (Phase 3 exit criteria)."""

from __future__ import annotations

import json

import pytest

from src.llm.client import LLMAuthError, LLMResponseError
from src.llm.ranker import fallback_rank, rank_candidates
from src.models.recommendations import FALLBACK_EXPLANATION


class FakeClient:
    def __init__(self, text: str | None = None, *, error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.calls = 0
        self.last_messages = None

    def complete(self, messages, *, temperature: float = 0.2) -> str:
        self.calls += 1
        self.last_messages = messages
        if self.error is not None:
            raise self.error
        assert self.text is not None
        return self.text


def test_rank_candidates_happy_path(sample_preferences, sample_candidates):
    raw = json.dumps(
        {
            "summary": "Best fits for a family South Indian meal.",
            "recommendations": [
                {
                    "name": "Dosa House",
                    "explanation": "Quick bites and liked masala dosa.",
                },
                {
                    "name": "Spice Garden",
                    "explanation": "High rating in Banashankari.",
                },
            ],
        }
    )
    client = FakeClient(raw)
    result = rank_candidates(
        sample_preferences,
        sample_candidates,
        top_k=2,
        client=client,
    )
    assert client.calls == 1
    assert result.used_fallback is False
    assert result.fallback_reason is None
    assert [item.name for item in result.recommendations] == ["Dosa House", "Spice Garden"]
    assert result.summary.startswith("Best fits")
    assert "candidate" in client.last_messages[0]["content"].casefold()


def test_hallucinations_dropped_then_fill_remaining(sample_preferences, sample_candidates):
    raw = json.dumps(
        {
            "recommendations": [
                {"name": "Fake Taj", "explanation": "Invented."},
                {"name": "Spice Garden", "explanation": "Real pick."},
            ]
        }
    )
    result = rank_candidates(
        sample_preferences,
        sample_candidates,
        top_k=3,
        client=FakeClient(raw),
    )
    assert result.used_fallback is False
    names = [item.name for item in result.recommendations]
    assert names[0] == "Spice Garden"
    assert set(names) <= {c.name for c in sample_candidates}
    assert len(names) == 3
    assert names[1:] == ["Dosa House", "Cafe Corner"]
    assert result.recommendations[1].explanation == FALLBACK_EXPLANATION


def test_llm_failure_uses_deterministic_fallback(sample_preferences, sample_candidates):
    result = rank_candidates(
        sample_preferences,
        sample_candidates,
        top_k=2,
        client=FakeClient(error=LLMResponseError("timeout")),
    )
    assert result.used_fallback is True
    assert result.fallback_reason == "llm_error"
    assert [item.name for item in result.recommendations] == ["Spice Garden", "Dosa House"]
    assert all(item.explanation == FALLBACK_EXPLANATION for item in result.recommendations)
    assert result.summary is not None


def test_auth_error_falls_back_without_crash(sample_preferences, sample_candidates):
    result = rank_candidates(
        sample_preferences,
        sample_candidates,
        top_k=1,
        client=FakeClient(error=LLMAuthError("missing key")),
    )
    assert result.used_fallback is True
    assert result.fallback_reason == "auth_error"
    assert result.recommendations[0].name == "Spice Garden"


def test_invalid_json_falls_back(sample_preferences, sample_candidates):
    result = rank_candidates(
        sample_preferences,
        sample_candidates,
        top_k=2,
        client=FakeClient("definitely not json"),
    )
    assert result.used_fallback is True
    assert result.fallback_reason == "parse_error"
    assert len(result.recommendations) == 2


def test_empty_candidates_skip_llm(sample_preferences):
    client = FakeClient(error=LLMResponseError("should not be called"))
    result = rank_candidates(sample_preferences, [], top_k=5, client=client)
    assert client.calls == 0
    assert result.recommendations == ()
    assert result.used_fallback is False


def test_fallback_rank_direct(sample_candidates):
    result = fallback_rank(sample_candidates, top_k=1, reason="manual")
    assert result.used_fallback is True
    assert result.fallback_reason == "manual"
    assert len(result.recommendations) == 1


def test_top_k_must_be_positive(sample_preferences, sample_candidates):
    with pytest.raises(ValueError, match="top_k"):
        rank_candidates(sample_preferences, sample_candidates, top_k=0, client=FakeClient("{}"))
