"""Integration tests for recommend() (O-03, O-04, happy path)."""

from __future__ import annotations

import json
import logging

import pandas as pd
import pytest

from src.config import Settings
from src.llm.client import LLMResponseError
from src.models.preferences import PreferenceValidationError, UserPreferences
from src.models.recommendations import FALLBACK_EXPLANATION
from src.services.recommend import recommend


def _settings(**overrides) -> Settings:
    base = dict(
        groq_api_key="",
        groq_base_url="https://api.groq.com/openai/v1",
        groq_model="test-model",
        llm_timeout_seconds=5.0,
        llm_max_retries=0,
        top_n=10,
        top_k=2,
        budget_low_max=400,
        budget_medium_max=800,
        cors_origins=("http://localhost:3000", "http://127.0.0.1:3000"),
    )
    base.update(overrides)
    return Settings(**base)


def _row(**overrides) -> dict:
    base = {
        "name": "Cafe",
        "name_display": "Cafe",
        "location": "Banashankari",
        "city": "Banashankari",
        "listed_cities": ["Banashankari"],
        "cuisines": ["south indian"],
        "cuisines_display": "South Indian",
        "rating": 4.2,
        "votes": 100,
        "cost_for_two": 300,
        "rest_type": "Casual Dining",
        "dish_liked": "Dosa",
        "listed_in_type": "Dine-out",
        "online_order": True,
        "book_table": False,
        "address": "1 Main Road, Bangalore",
        "url": "https://www.zomato.com/bangalore/cafe",
        "review_snippet": "",
        "menu_snippet": "",
    }
    base.update(overrides)
    return base


def _frame(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


class FakeClient:
    def __init__(self, text: str | None = None, *, error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.calls = 0

    def complete(self, messages, *, temperature: float = 0.2) -> str:
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.text is not None
        return self.text


@pytest.fixture
def sample_frame() -> pd.DataFrame:
    return _frame(
        _row(name="Spice Garden", name_display="Spice Garden", rating=4.5, votes=220, cost_for_two=350),
        _row(
            name="Dosa House",
            name_display="Dosa House",
            rating=4.3,
            votes=180,
            cost_for_two=250,
            rest_type="Quick Bites",
            dish_liked="Masala Dosa",
        ),
        _row(
            name="Far Place",
            name_display="Far Place",
            location="Indiranagar",
            city="Indiranagar",
            listed_cities=["Indiranagar"],
            rating=4.9,
            votes=500,
            cost_for_two=250,
        ),
    )


def test_recommend_happy_path_with_mocked_llm(sample_frame, caplog):
    client = FakeClient(
        json.dumps(
            {
                "summary": "Good South Indian picks nearby.",
                "recommendations": [
                    {
                        "name": "Dosa House",
                        "explanation": "Quick bites with liked Masala Dosa.",
                    },
                    {
                        "name": "Spice Garden",
                        "explanation": "High rating in Banashankari.",
                    },
                ],
            }
        )
    )
    prefs = UserPreferences(
        location="Banashankari",
        budget="low",
        cuisine="South Indian",
        min_rating=4.0,
        additional_preferences="family friendly",
    )
    with caplog.at_level(logging.INFO, logger="src.services.recommend"):
        result = recommend(
            prefs,
            restaurants=sample_frame,
            client=client,
            settings=_settings(),
        )

    assert client.calls == 1
    assert result.used_fallback is False
    assert [item.name for item in result.recommendations] == ["Dosa House", "Spice Garden"]
    assert result.recommendations[0].explanation.startswith("Quick bites")
    assert result.summary.startswith("Good South Indian")
    assert result.matched_count == 2
    assert result.candidates_sent == 2
    assert result.rows_in == 3
    assert "filter_ms" in result.timings_ms
    assert "rank_ms" in result.timings_ms
    assert "total_ms" in result.timings_ms
    assert "recommend.done" in caplog.text
    assert "gsk_" not in caplog.text


def test_recommend_accepts_mapping_preferences(sample_frame):
    client = FakeClient(
        json.dumps(
            {
                "recommendations": [
                    {"name": "Spice Garden", "explanation": "Top rated match."},
                ]
            }
        )
    )
    result = recommend(
        {
            "location": "Banashankari",
            "budget": "low",
            "cuisine": "South Indian",
            "min_rating": 4.0,
        },
        restaurants=sample_frame,
        client=client,
        settings=_settings(top_k=1),
    )
    assert [item.name for item in result.recommendations] == ["Spice Garden"]
    assert result.candidates_sent == 2


def test_empty_candidates_skip_llm_and_return_message(sample_frame):
    client = FakeClient(error=LLMResponseError("should not be called"))
    # Impossible rating keeps the empty path after full relaxation.
    result = recommend(
        UserPreferences(location="Banashankari", budget="low", cuisine="South Indian", min_rating=5.0),
        restaurants=_frame(
            _row(name="Low", name_display="Low", rating=3.0, cost_for_two=200),
        ),
        client=client,
        settings=_settings(),
    )
    assert client.calls == 0
    assert result.recommendations == ()
    assert result.used_fallback is False
    assert result.candidates_sent == 0
    assert result.message
    assert "minimum rating" in result.message.casefold()
    assert result.timings_ms["rank_ms"] == 0.0


def test_llm_failure_returns_deterministic_fallback(sample_frame):
    result = recommend(
        UserPreferences(location="Banashankari", budget="low", cuisine="South Indian", min_rating=4.0),
        restaurants=sample_frame,
        client=FakeClient(error=LLMResponseError("timeout")),
        settings=_settings(top_k=2),
    )
    assert result.used_fallback is True
    assert result.fallback_reason == "llm_error"
    assert [item.name for item in result.recommendations] == ["Spice Garden", "Dosa House"]
    assert all(item.explanation == FALLBACK_EXPLANATION for item in result.recommendations)
    assert result.candidates_sent == 2
    assert result.message is not None or result.matched_count == 2


def test_invalid_preferences_raise_before_loading():
    with pytest.raises(PreferenceValidationError):
        recommend(
            {},
            restaurants=_frame(_row()),
            client=FakeClient("{}"),
            settings=_settings(),
        )
