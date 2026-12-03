"""Build Groq chat messages for ranking filtered restaurant candidates."""

from __future__ import annotations

import json
from typing import Any

from src.models.preferences import RestaurantCandidate, UserPreferences

DEFAULT_TOP_K = 5

SYSTEM_PROMPT = """\
You are a restaurant recommendation assistant for a Zomato-style catalog of \
Bangalore restaurants.

Rules:
1. Rank ONLY from the candidate restaurants provided in the user message.
2. Never invent restaurants, ratings, costs, cuisines, dishes, or locations.
3. Prefer candidates that best match the user's hard preferences and soft preferences.
4. Soft preferences guide ranking and explanations; they do not invent new facts.
5. If a soft preference cannot be confirmed from candidate fields, still rank the \
best available options and mention the limitation briefly.
6. Explanations must be 1-3 sentences and cite only attributes present on that candidate \
(cuisine, cost_for_two, rating, votes, rest_type, dish_liked, location, online_order, \
book_table, listed_in_type).
7. Return JSON only. No markdown fences. No commentary outside JSON.

Required JSON shape:
{
  "summary": "optional short overview of the shortlist",
  "recommendations": [
    {
      "name": "exact candidate name",
      "explanation": "why this restaurant fits"
    }
  ]
}

Return at most top_k recommendations, ordered best-first. Use fewer only when fewer \
candidates exist. Do not invent extras to fill top_k.
"""


def build_preference_payload(preferences: UserPreferences) -> dict[str, Any]:
    """Compact preference object for the user message."""
    payload: dict[str, Any] = {
        "min_rating": preferences.min_rating,
    }
    if preferences.location:
        payload["location"] = preferences.location
    if preferences.budget:
        payload["budget"] = preferences.budget
    if preferences.cuisine:
        payload["cuisine"] = list(preferences.cuisine)
    if preferences.additional_preferences:
        payload["additional_preferences"] = preferences.additional_preferences
    return payload


def candidates_for_prompt(
    candidates: list[RestaurantCandidate] | tuple[RestaurantCandidate, ...],
) -> list[dict[str, object]]:
    """Serialize candidates with the allowlisted prompt fields only."""
    return [candidate.to_prompt_dict() for candidate in candidates]


def effective_top_k(
    top_k: int,
    candidate_count: int,
) -> int:
    """Ask for at most the available candidate count."""
    if top_k < 1:
        raise ValueError("top_k must be >= 1.")
    if candidate_count < 0:
        raise ValueError("candidate_count must be >= 0.")
    return min(top_k, candidate_count)


def build_user_prompt(
    preferences: UserPreferences,
    candidates: list[RestaurantCandidate] | tuple[RestaurantCandidate, ...],
    *,
    top_k: int = DEFAULT_TOP_K,
) -> str:
    """Assemble the JSON user payload: prefs, top_k, and candidates."""
    count = len(candidates)
    if count == 0:
        raise ValueError("Cannot build a ranking prompt with zero candidates.")
    ask_for = effective_top_k(top_k, count)
    body = {
        "task": (
            f"Rank up to {ask_for} restaurants from candidates that best fit "
            "the preferences. Explain each pick using only candidate fields."
        ),
        "top_k": ask_for,
        "preferences": build_preference_payload(preferences),
        "candidates": candidates_for_prompt(candidates),
    }
    return json.dumps(body, ensure_ascii=False, indent=2)


def build_messages(
    preferences: UserPreferences,
    candidates: list[RestaurantCandidate] | tuple[RestaurantCandidate, ...],
    *,
    top_k: int = DEFAULT_TOP_K,
) -> list[dict[str, str]]:
    """Return system + user messages for the Groq chat completion call."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_user_prompt(preferences, candidates, top_k=top_k),
        },
    ]
