"""Outbound recommendation contracts produced by the LLM ranker."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.models.preferences import RestaurantCandidate

FALLBACK_EXPLANATION = "Selected by rating and popularity."
FALLBACK_SUMMARY = (
    "AI ranking was unavailable, so these picks are ordered by rating and votes."
)


def display_cuisine(candidate: RestaurantCandidate) -> str:
    if candidate.cuisines:
        return ", ".join(candidate.cuisines)
    return ""


def source_fields(candidate: RestaurantCandidate) -> dict[str, object]:
    fields: dict[str, object] = {
        "location": candidate.location,
        "votes": candidate.votes,
        "online_order": candidate.online_order,
        "book_table": candidate.book_table,
    }
    if candidate.city:
        fields["city"] = candidate.city
    if candidate.rest_type:
        fields["rest_type"] = candidate.rest_type
    if candidate.dish_liked:
        fields["dish_liked"] = candidate.dish_liked
    if candidate.listed_in_type:
        fields["listed_in_type"] = candidate.listed_in_type
    if candidate.address:
        fields["address"] = candidate.address
    if candidate.url:
        fields["url"] = candidate.url
    return fields


class Recommendation:
    """One ranked restaurant ready for the UI."""

    __slots__ = (
        "rank",
        "name",
        "cuisine",
        "rating",
        "estimated_cost",
        "explanation",
        "source_fields",
    )

    def __init__(
        self,
        *,
        rank: int,
        name: str,
        cuisine: str,
        rating: float | str | None,
        estimated_cost: int | float | str | None,
        explanation: str,
        source_fields: dict[str, object] | None = None,
    ) -> None:
        self.rank = rank
        self.name = name
        self.cuisine = cuisine
        self.rating = rating
        self.estimated_cost = estimated_cost
        self.explanation = explanation
        self.source_fields = source_fields

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "rank": self.rank,
            "name": self.name,
            "cuisine": self.cuisine,
            "rating": self.rating,
            "estimated_cost": self.estimated_cost,
            "explanation": self.explanation,
        }
        if self.source_fields:
            payload["source_fields"] = dict(self.source_fields)
        return payload

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Recommendation):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    def __repr__(self) -> str:
        return (
            "Recommendation("
            f"rank={self.rank!r}, name={self.name!r}, cuisine={self.cuisine!r}, "
            f"rating={self.rating!r}, estimated_cost={self.estimated_cost!r})"
        )


class RecommendationResult:
    """Ranked shortlist plus optional summary, fallback, and filter context."""

    __slots__ = (
        "recommendations",
        "summary",
        "used_fallback",
        "fallback_reason",
        "message",
        "relaxations",
        "location_suggestions",
        "matched_count",
        "candidates_sent",
        "rows_in",
        "timings_ms",
    )

    def __init__(
        self,
        *,
        recommendations: tuple[Recommendation, ...] | list[Recommendation],
        summary: str | None = None,
        used_fallback: bool = False,
        fallback_reason: str | None = None,
        message: str | None = None,
        relaxations: tuple[dict[str, str], ...] | list[dict[str, str]] = (),
        location_suggestions: tuple[str, ...] | list[str] = (),
        matched_count: int = 0,
        candidates_sent: int = 0,
        rows_in: int = 0,
        timings_ms: dict[str, float] | None = None,
    ) -> None:
        self.recommendations = tuple(recommendations)
        self.summary = summary
        self.used_fallback = used_fallback
        self.fallback_reason = fallback_reason
        self.message = message
        self.relaxations = tuple(dict(item) for item in relaxations)
        self.location_suggestions = tuple(location_suggestions)
        self.matched_count = matched_count
        self.candidates_sent = candidates_sent
        self.rows_in = rows_in
        self.timings_ms = dict(timings_ms) if timings_ms else {}

    def to_dict(self) -> dict[str, object]:
        return {
            "summary": self.summary,
            "recommendations": [item.to_dict() for item in self.recommendations],
            "used_fallback": self.used_fallback,
            "fallback_reason": self.fallback_reason,
            "message": self.message,
            "relaxations": [dict(item) for item in self.relaxations],
            "location_suggestions": list(self.location_suggestions),
            "matched_count": self.matched_count,
            "candidates_sent": self.candidates_sent,
            "rows_in": self.rows_in,
            "timings_ms": dict(self.timings_ms),
        }

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, RecommendationResult):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    def __repr__(self) -> str:
        return (
            "RecommendationResult("
            f"count={len(self.recommendations)}, used_fallback={self.used_fallback!r}, "
            f"candidates_sent={self.candidates_sent!r})"
        )
