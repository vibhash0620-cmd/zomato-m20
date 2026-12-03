"""Rank candidates with Groq, with deterministic rating/votes fallback."""

from __future__ import annotations

import logging
from typing import Sequence

from src.llm.client import ChatClient, GroqClient, LLMAuthError, LLMError
from src.llm.prompt_builder import DEFAULT_TOP_K, build_messages, effective_top_k
from src.llm.response_parser import ParseError, parse_recommendations
from src.models.preferences import RestaurantCandidate, UserPreferences
from src.models.recommendations import (
    FALLBACK_EXPLANATION,
    FALLBACK_SUMMARY,
    Recommendation,
    RecommendationResult,
    display_cuisine,
    source_fields,
)

logger = logging.getLogger(__name__)


def fallback_rank(
    candidates: Sequence[RestaurantCandidate],
    *,
    top_k: int = DEFAULT_TOP_K,
    reason: str = "llm_unavailable",
) -> RecommendationResult:
    """Deterministic top-k by rating, then votes (candidates are already pre-ranked)."""
    if top_k < 1:
        raise ValueError("top_k must be >= 1.")
    limit = min(top_k, len(candidates))
    picks = [
        Recommendation(
            rank=index,
            name=candidate.name,
            cuisine=display_cuisine(candidate),
            rating=candidate.rating,
            estimated_cost=candidate.cost_for_two,
            explanation=FALLBACK_EXPLANATION,
            source_fields=source_fields(candidate),
        )
        for index, candidate in enumerate(candidates[:limit], start=1)
    ]
    summary = FALLBACK_SUMMARY if picks else None
    return RecommendationResult(
        recommendations=tuple(picks),
        summary=summary,
        used_fallback=True,
        fallback_reason=reason,
    )


def _fill_to_top_k(
    result: RecommendationResult,
    candidates: Sequence[RestaurantCandidate],
    *,
    top_k: int,
) -> RecommendationResult:
    """Keep LLM order, then append unused candidates until top_k if needed."""
    limit = effective_top_k(top_k, len(candidates))
    if len(result.recommendations) >= limit:
        if len(result.recommendations) == limit:
            return result
        trimmed = tuple(result.recommendations[:limit])
        return RecommendationResult(
            recommendations=trimmed,
            summary=result.summary,
            used_fallback=result.used_fallback,
            fallback_reason=result.fallback_reason,
        )

    chosen = {item.name for item in result.recommendations}
    filled = list(result.recommendations)
    for candidate in candidates:
        if len(filled) >= limit:
            break
        if candidate.name in chosen:
            continue
        chosen.add(candidate.name)
        filled.append(
            Recommendation(
                rank=len(filled) + 1,
                name=candidate.name,
                cuisine=display_cuisine(candidate),
                rating=candidate.rating,
                estimated_cost=candidate.cost_for_two,
                explanation=FALLBACK_EXPLANATION,
                source_fields=source_fields(candidate),
            )
        )
    return RecommendationResult(
        recommendations=tuple(filled),
        summary=result.summary,
        used_fallback=False,
        fallback_reason=None,
    )


def rank_candidates(
    preferences: UserPreferences,
    candidates: Sequence[RestaurantCandidate],
    *,
    top_k: int = DEFAULT_TOP_K,
    client: ChatClient | None = None,
    temperature: float = 0.2,
) -> RecommendationResult:
    """Call Groq to rank candidates; fall back to rating/votes on failure.

    Empty candidate lists skip the LLM and return an empty result. Auth errors
    also fall back so a missing key does not crash the recommendation path;
    ``fallback_reason`` explains why.
    """
    if top_k < 1:
        raise ValueError("top_k must be >= 1.")
    if not candidates:
        return RecommendationResult(
            recommendations=(),
            summary=None,
            used_fallback=False,
            fallback_reason=None,
        )

    llm = client
    try:
        if llm is None:
            llm = GroqClient()
        messages = build_messages(preferences, candidates, top_k=top_k)
        raw = llm.complete(messages, temperature=temperature)
        parsed = parse_recommendations(raw, candidates, top_k=top_k)
        return _fill_to_top_k(parsed, candidates, top_k=top_k)
    except LLMAuthError as exc:
        logger.warning("Groq auth failed; using fallback ranking: %s", exc)
        return fallback_rank(candidates, top_k=top_k, reason="auth_error")
    except (LLMError, ParseError, ValueError, TypeError) as exc:
        logger.warning("Groq ranking failed; using fallback ranking: %s", exc)
        reason = "parse_error" if isinstance(exc, ParseError) else "llm_error"
        return fallback_rank(candidates, top_k=top_k, reason=reason)
