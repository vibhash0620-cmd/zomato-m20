"""Shared data contracts."""

from src.models.preferences import (
    DEFAULT_MIN_RATING,
    SOFT_PREFERENCE_MAX_CHARS,
    PreferenceValidationError,
    RestaurantCandidate,
    UserPreferences,
    match_key,
)
from src.models.recommendations import (
    FALLBACK_EXPLANATION,
    FALLBACK_SUMMARY,
    Recommendation,
    RecommendationResult,
    display_cuisine,
    source_fields,
)

__all__ = [
    "DEFAULT_MIN_RATING",
    "FALLBACK_EXPLANATION",
    "FALLBACK_SUMMARY",
    "SOFT_PREFERENCE_MAX_CHARS",
    "PreferenceValidationError",
    "Recommendation",
    "RecommendationResult",
    "RestaurantCandidate",
    "UserPreferences",
    "display_cuisine",
    "match_key",
    "source_fields",
]
