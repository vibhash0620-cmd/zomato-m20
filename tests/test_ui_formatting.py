"""UI formatting helpers (no Streamlit runtime required)."""

from src.models.recommendations import Recommendation, RecommendationResult
from src.ui.formatting import (
    budget_chip_label,
    build_preference_payload,
    clamp_explanation,
    cuisine_chips,
    empty_state_tips,
    escape_text,
    format_cost,
    format_cuisine,
    format_rating,
    result_location_line,
)


def test_escape_text_prevents_html_injection():
    assert escape_text('<script>alert("x")</script>') == (
        "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    )


def test_format_rating_and_cost():
    assert format_rating(4.0) == "4"
    assert format_rating(4.5) == "4.5"
    assert format_rating(None) == "—"
    assert format_cost(1200) == "₹1,200 for two"
    assert format_cost(None) == "—"
    assert format_cuisine("") == "—"
    assert format_cuisine("South Indian") == "South Indian"
    assert budget_chip_label("medium") == "₹₹ Medium"
    assert cuisine_chips("North Indian, Chinese, Cafe") == [
        "North Indian",
        "Chinese",
        "Cafe",
    ]


def test_build_preference_payload_trims_and_defaults():
    payload = build_preference_payload(
        location="  Banashankari ",
        budget="low",
        cuisine=" South Indian ",
        min_rating=4.0,
        additional_preferences=" family friendly ",
    )
    assert payload["location"] == "Banashankari"
    assert payload["budget"] == "low"
    assert payload["cuisine"] == "South Indian"
    assert payload["min_rating"] == 4.0
    assert payload["additional_preferences"] == "family friendly"


def test_build_preference_payload_allows_optional_cuisine():
    payload = build_preference_payload(
        location="BTM",
        budget="medium",
        cuisine="",
        min_rating=3.5,
        additional_preferences="",
    )
    assert payload["cuisine"] is None
    assert payload["additional_preferences"] is None


def test_clamp_explanation():
    short, truncated = clamp_explanation("Nice place.")
    assert short == "Nice place."
    assert truncated is False
    long_text = "word " * 200
    visible, truncated = clamp_explanation(long_text, limit=40)
    assert truncated is True
    assert len(visible) <= 40


def test_result_location_line_and_empty_tips():
    item = Recommendation(
        rank=1,
        name="Cafe",
        cuisine="Cafe",
        rating=4.1,
        estimated_cost=400,
        explanation="Good",
        source_fields={"location": "Banashankari", "city": "Banashankari"},
    )
    assert result_location_line(item) == "Banashankari"
    result = RecommendationResult(
        recommendations=(),
        message="Nothing matched.",
        location_suggestions=("Banashankari", "Basavanagudi"),
    )
    tips = empty_state_tips(result)
    assert tips[0].startswith("Did you mean:")
    assert "Banashankari" in tips[0]
