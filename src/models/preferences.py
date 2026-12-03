"""Validated user preferences and the restaurant records sent to ranking.

Hard preferences are location, budget, and cuisine. Soft text is kept for a later
ranking step and never selects rows by itself.

Policies locked here:

- At least one of location, cuisine, or budget is required.
- Omitted ``min_rating`` defaults to 3.5. Values must be numbers from 0 through 5.
- Budget is ``low``, ``medium``, or ``high`` (case-insensitive).
- Multiple cuisines are stored as a list and matched as OR later.
- Soft preferences are trimmed and truncated to 500 characters.
"""

from __future__ import annotations

import math
import re

DEFAULT_MIN_RATING = 3.5
SOFT_PREFERENCE_MAX_CHARS = 500
_LOCATION_MAX_CHARS = 120
_CUISINE_MAX_CHARS = 80

_BUDGETS = frozenset({"low", "medium", "high"})
_RATING_TEXT = re.compile(r"^\d+(?:\.\d+)?$")
_DISPLAY_NOISE = re.compile(r"[^\w\s&'.-]", re.UNICODE)

_EMPTY_MESSAGE = "Provide at least one of location, cuisine, or budget."
_RATING_MESSAGE = "min_rating must be a number from 0 to 5."
_BUDGET_MESSAGE = "budget must be one of: low, medium, high."


class PreferenceValidationError(ValueError):
    """Raised when user preferences are missing or not usable."""


def match_key(value: str) -> str:
    """Case-folded key used for location and cuisine comparison.

    Hyphens become spaces, ``&`` becomes ``and``, and other punctuation is
    removed so ``Indo-Chinese`` and ``Fish & Chips`` compare stably.
    """
    text = value.casefold().replace("&", " and ").replace("'", "").replace("’", "")
    text = text.replace("-", " ")
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _clean_display(value: str, limit: int) -> str:
    text = _DISPLAY_NOISE.sub(" ", value.replace("\x00", " "))
    return " ".join(text.split())[:limit].strip()


def _clean_location(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PreferenceValidationError("location must be text.")
    text = _clean_display(value, _LOCATION_MAX_CHARS)
    if not match_key(text):
        return ""
    return text


def _clean_budget(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PreferenceValidationError(_BUDGET_MESSAGE)
    text = " ".join(value.split()).casefold()
    if not text:
        return None
    if text not in _BUDGETS:
        raise PreferenceValidationError(_BUDGET_MESSAGE)
    return text


def _clean_cuisines(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        parts = value.split(",")
    elif isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            if item is None:
                continue
            if not isinstance(item, str):
                raise PreferenceValidationError("cuisine must be text or a list of text values.")
            parts.extend(item.split(","))
    else:
        raise PreferenceValidationError("cuisine must be text or a list of text values.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        phrase = _clean_display(part, _CUISINE_MAX_CHARS)
        key = match_key(phrase)
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(phrase)
    return tuple(cleaned)


def _clean_min_rating(value: object) -> float:
    if value is None:
        return DEFAULT_MIN_RATING
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return DEFAULT_MIN_RATING
        if _RATING_TEXT.fullmatch(text) is None:
            raise PreferenceValidationError(_RATING_MESSAGE)
        number = float(text)
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PreferenceValidationError(_RATING_MESSAGE)
    else:
        number = float(value)
    if math.isnan(number) or math.isinf(number) or number < 0 or number > 5:
        raise PreferenceValidationError(_RATING_MESSAGE)
    return number


def _clean_soft(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PreferenceValidationError("additional_preferences must be text.")
    text = "".join(ch if ch.isprintable() else " " for ch in value.replace("\x00", " "))
    return " ".join(text.split())[:SOFT_PREFERENCE_MAX_CHARS]


class UserPreferences:
    """Hard filters plus optional soft text.

    Constructing this object validates and normalizes the inputs. ``min_rating``
    is always a float afterwards; pass ``None`` or omit it to use 3.5.
    """

    __slots__ = (
        "location",
        "budget",
        "cuisine",
        "min_rating",
        "additional_preferences",
    )

    def __init__(
        self,
        location: object = None,
        budget: object = None,
        cuisine: object = None,
        min_rating: object = None,
        additional_preferences: object = None,
    ) -> None:
        location_text = _clean_location(location)
        budget_text = _clean_budget(budget)
        cuisine_values = _clean_cuisines(cuisine)
        rating = _clean_min_rating(min_rating)
        soft = _clean_soft(additional_preferences)
        if not (location_text or cuisine_values or budget_text):
            raise PreferenceValidationError(_EMPTY_MESSAGE)
        self.location = location_text
        self.budget = budget_text
        self.cuisine = cuisine_values
        self.min_rating = rating
        self.additional_preferences = soft

    def to_dict(self) -> dict[str, object]:
        return {
            "location": self.location,
            "budget": self.budget,
            "cuisine": list(self.cuisine),
            "min_rating": self.min_rating,
            "additional_preferences": self.additional_preferences,
        }

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UserPreferences):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    def __repr__(self) -> str:
        return (
            "UserPreferences("
            f"location={self.location!r}, budget={self.budget!r}, "
            f"cuisine={self.cuisine!r}, min_rating={self.min_rating!r}, "
            f"additional_preferences={self.additional_preferences!r})"
        )


class RestaurantCandidate:
    """One compact restaurant row safe to show or send for ranking."""

    __slots__ = (
        "name",
        "location",
        "city",
        "cuisines",
        "rating",
        "votes",
        "cost_for_two",
        "rest_type",
        "dish_liked",
        "listed_in_type",
        "online_order",
        "book_table",
        "address",
        "url",
    )

    def __init__(
        self,
        *,
        name: str,
        location: str,
        city: str,
        cuisines: tuple[str, ...],
        rating: float | None,
        votes: int,
        cost_for_two: int | None,
        rest_type: str,
        dish_liked: str,
        listed_in_type: str,
        online_order: bool,
        book_table: bool,
        address: str,
        url: str,
    ) -> None:
        self.name = name
        self.location = location
        self.city = city
        self.cuisines = cuisines
        self.rating = rating
        self.votes = votes
        self.cost_for_two = cost_for_two
        self.rest_type = rest_type
        self.dish_liked = dish_liked
        self.listed_in_type = listed_in_type
        self.online_order = online_order
        self.book_table = book_table
        self.address = address
        self.url = url

    def to_prompt_dict(self) -> dict[str, object]:
        """Small JSON-ready payload. Review and menu blobs are omitted."""
        dish = self.dish_liked
        if len(dish) > 180:
            dish = dish[:179].rstrip() + "…"
        payload: dict[str, object] = {
            "name": self.name,
            "location": self.location,
            "cuisines": list(self.cuisines),
            "rating": self.rating,
            "votes": self.votes,
            "online_order": self.online_order,
            "book_table": self.book_table,
        }
        if self.city:
            payload["city"] = self.city
        if self.cost_for_two is not None:
            payload["cost_for_two"] = self.cost_for_two
        if self.rest_type:
            payload["rest_type"] = self.rest_type
        if dish:
            payload["dish_liked"] = dish
        if self.listed_in_type:
            payload["listed_in_type"] = self.listed_in_type
        if self.address:
            payload["address"] = self.address
        if self.url:
            payload["url"] = self.url.split("?", 1)[0]
        return payload
