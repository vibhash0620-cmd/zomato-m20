"""Pure display helpers for the Streamlit UI (no Streamlit imports)."""

from __future__ import annotations

import html
from typing import Any

from src.models.preferences import DEFAULT_MIN_RATING
from src.models.recommendations import Recommendation, RecommendationResult

BUDGET_OPTIONS = ("", "low", "medium", "high")
BUDGET_LABELS = {
    "": "Any",
    "low": "₹ Low · ≤ ₹400 for two",
    "medium": "₹₹ Med · ₹401–₹800 for two",
    "high": "₹₹₹ High · > ₹800 for two",
}
BUDGET_CHIP_LABELS = {
    "": "Any",
    "low": "₹ Low",
    "medium": "₹₹ Medium",
    "high": "₹₹₹ High",
}


def budget_chip_label(value: object) -> str:
    key = str(value or "").strip().lower()
    return BUDGET_CHIP_LABELS.get(key, str(value or "—"))


def cuisine_chips(value: object, *, limit: int = 4) -> list[str]:
    """Split a cuisine string into short chips for recommendation cards."""
    raw = str(value or "").strip()
    if not raw:
        return []
    parts = [part.strip() for part in raw.replace("|", ",").split(",") if part.strip()]
    return parts[:limit]


def location_label(value: str) -> str:
    return "Any location" if not value else value


def cuisine_label(value: str) -> str:
    return "Any cuisine (optional)" if not value else value


def escape_text(value: object) -> str:
    """HTML-escape text before injecting into custom markup."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def format_rating(value: object) -> str:
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number == int(number):
        return f"{int(number)}"
    return f"{number:.1f}"


def format_cost(value: object) -> str:
    if value is None or value == "":
        return "—"
    try:
        amount = int(float(value))
    except (TypeError, ValueError):
        return str(value)
    return f"₹{amount:,} for two"


def format_cuisine(value: object) -> str:
    text = str(value or "").strip()
    return text or "—"


def build_preference_payload(
    *,
    location: str,
    budget: str,
    cuisine: str,
    min_rating: float,
    additional_preferences: str,
) -> dict[str, Any]:
    """Map form values into the recommend() preference dict."""
    payload: dict[str, Any] = {
        "location": location.strip() or None,
        "budget": budget.strip() or None,
        "cuisine": cuisine.strip() or None,
        "min_rating": float(min_rating) if min_rating is not None else DEFAULT_MIN_RATING,
        "additional_preferences": additional_preferences.strip() or None,
    }
    return payload


def clamp_explanation(text: str, *, limit: int = 420) -> tuple[str, bool]:
    """Return (visible_text, was_truncated)."""
    cleaned = " ".join((text or "").split())
    if len(cleaned) <= limit:
        return cleaned, False
    return cleaned[: limit - 1].rstrip() + "…", True


def result_location_line(item: Recommendation) -> str:
    fields = item.source_fields or {}
    location = str(fields.get("location") or "").strip()
    city = str(fields.get("city") or "").strip()
    if location and city and match_casefold(location) != match_casefold(city):
        return f"{location} · {city}"
    return location or city


def match_casefold(value: str) -> str:
    return value.casefold()


def empty_state_tips(result: RecommendationResult) -> list[str]:
    tips = [
        "Try a broader location such as Bangalore.",
        "Lower the minimum rating (default is 3.5).",
        "Leave cuisine blank, or try a more common cuisine.",
        "Widen or clear the budget band.",
    ]
    if result.location_suggestions:
        joined = ", ".join(result.location_suggestions[:5])
        tips.insert(0, f"Did you mean: {joined}?")
    return tips
