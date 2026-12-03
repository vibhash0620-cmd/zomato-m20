"""Parse and validate Groq JSON into RecommendationResult with guardrails."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from src.models.preferences import RestaurantCandidate
from src.models.recommendations import (
    Recommendation,
    RecommendationResult,
    display_cuisine,
    source_fields,
)

logger = logging.getLogger(__name__)

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_EXPLANATION_MAX_CHARS = 600
_SUMMARY_MAX_CHARS = 400


class ParseError(ValueError):
    """Raised when the model output cannot yield any valid recommendations."""


def _strip_fences(text: str) -> str:
    stripped = text.strip()
    match = _FENCE_RE.search(stripped)
    if match:
        return match.group(1).strip()
    return stripped


def _extract_json_object(text: str) -> Any:
    cleaned = _strip_fences(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def _as_nonempty_str(value: object, *, field: str) -> str:
    if not isinstance(value, str):
        raise ParseError(f"{field} must be text.")
    text = " ".join(value.split())
    if not text:
        raise ParseError(f"{field} must not be empty.")
    return text


def _clean_explanation(value: object) -> str:
    text = _as_nonempty_str(value, field="explanation")
    if len(text) > _EXPLANATION_MAX_CHARS:
        text = text[: _EXPLANATION_MAX_CHARS - 1].rstrip() + "…"
    return text


def _clean_summary(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text:
        return None
    if len(text) > _SUMMARY_MAX_CHARS:
        text = text[: _SUMMARY_MAX_CHARS - 1].rstrip() + "…"
    return text


def _index_candidates(
    candidates: list[RestaurantCandidate] | tuple[RestaurantCandidate, ...],
) -> dict[str, RestaurantCandidate]:
    """Map exact candidate names. First occurrence wins for duplicate names."""
    index: dict[str, RestaurantCandidate] = {}
    for candidate in candidates:
        if candidate.name not in index:
            index[candidate.name] = candidate
    return index


def parse_recommendations(
    raw_text: str,
    candidates: list[RestaurantCandidate] | tuple[RestaurantCandidate, ...],
    *,
    top_k: int,
) -> RecommendationResult:
    """Validate model JSON, drop hallucinations/dupes, and enrich from candidates.

    Display fields (cuisine, rating, cost) always come from the candidate record so
    the UI never trusts invented facts. Only ``name``, ``explanation``, and optional
    ``summary`` are taken from the model.
    """
    if top_k < 1:
        raise ValueError("top_k must be >= 1.")
    if not candidates:
        raise ParseError("No candidates available to validate recommendations against.")

    try:
        payload = _extract_json_object(raw_text)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ParseError(f"LLM output was not valid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ParseError("LLM JSON root must be an object.")

    rows = payload.get("recommendations")
    if rows is None and isinstance(payload.get("ranked"), list):
        rows = payload["ranked"]
    if not isinstance(rows, list):
        raise ParseError("LLM JSON must include a recommendations array.")

    by_name = _index_candidates(candidates)
    limit = min(top_k, len(candidates))
    selected: list[Recommendation] = []
    seen: set[str] = set()

    for item in rows:
        if len(selected) >= limit:
            break
        if not isinstance(item, dict):
            logger.info("Skipping non-object recommendation row")
            continue
        try:
            name = _as_nonempty_str(item.get("name"), field="name")
            explanation = _clean_explanation(item.get("explanation"))
        except ParseError as exc:
            logger.info("Skipping invalid recommendation row: %s", exc)
            continue
        if name not in by_name:
            logger.info("Dropping hallucinated restaurant name: %s", name)
            continue
        if name in seen:
            logger.info("Dropping duplicate restaurant name: %s", name)
            continue
        candidate = by_name[name]
        seen.add(name)
        selected.append(
            Recommendation(
                rank=len(selected) + 1,
                name=candidate.name,
                cuisine=display_cuisine(candidate),
                rating=candidate.rating,
                estimated_cost=candidate.cost_for_two,
                explanation=explanation,
                source_fields=source_fields(candidate),
            )
        )

    if not selected:
        raise ParseError("No recommendations matched the candidate set.")

    return RecommendationResult(
        recommendations=tuple(selected),
        summary=_clean_summary(payload.get("summary")),
        used_fallback=False,
        fallback_reason=None,
    )
