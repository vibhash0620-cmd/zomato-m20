"""Orchestrate validate → load → filter → Groq rank into one recommend() call."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import Settings, get_settings
from src.filtering.candidate_filter import FilterResult, filter_candidates
from src.ingestion.load_dataset import load_restaurants
from src.llm.client import ChatClient
from src.llm.ranker import rank_candidates
from src.models.preferences import PreferenceValidationError, UserPreferences
from src.models.recommendations import RecommendationResult

logger = logging.getLogger(__name__)


def _coerce_preferences(
    preferences: UserPreferences | Mapping[str, Any],
) -> UserPreferences:
    if isinstance(preferences, UserPreferences):
        return preferences
    if isinstance(preferences, Mapping):
        return UserPreferences(**dict(preferences))
    raise TypeError(
        "preferences must be UserPreferences or a mapping of preference fields."
    )


def _relaxation_payload(filter_result: FilterResult) -> tuple[dict[str, str], ...]:
    return tuple(
        {"code": item.code, "detail": item.detail} for item in filter_result.relaxations
    )


def _attach_filter_context(
    result: RecommendationResult,
    filter_result: FilterResult,
    *,
    timings_ms: dict[str, float],
) -> RecommendationResult:
    return RecommendationResult(
        recommendations=result.recommendations,
        summary=result.summary,
        used_fallback=result.used_fallback,
        fallback_reason=result.fallback_reason,
        message=filter_result.message or None,
        relaxations=_relaxation_payload(filter_result),
        location_suggestions=filter_result.location_suggestions,
        matched_count=filter_result.matched_count,
        candidates_sent=len(filter_result.candidates),
        rows_in=filter_result.rows_in,
        timings_ms=timings_ms,
    )


def recommend(
    preferences: UserPreferences | Mapping[str, Any],
    *,
    restaurants: pd.DataFrame | None = None,
    client: ChatClient | None = None,
    settings: Settings | None = None,
    top_n: int | None = None,
    top_k: int | None = None,
    cache_path: Path | str | None = None,
) -> RecommendationResult:
    """Run the full recommendation pipeline and return a UI-ready result.

    Flow: validate preferences → load processed restaurants → hard-filter to
    top-N → Groq rank/explain → parse/guardrails. Empty filter results skip the
    LLM. LLM failures fall back to rating/votes ranking inside the ranker.

    Inject ``restaurants`` and ``client`` for tests. Preference validation errors
    and ingestion failures propagate to the caller.
    """
    started = time.perf_counter()
    timings_ms: dict[str, float] = {}
    cfg = settings or get_settings()
    resolved_top_n = cfg.top_n if top_n is None else top_n
    resolved_top_k = cfg.top_k if top_k is None else top_k

    prefs = _coerce_preferences(preferences)
    logger.info(
        "recommend.start location=%r budget=%r cuisine=%s min_rating=%s soft_len=%s "
        "top_n=%s top_k=%s",
        prefs.location or None,
        prefs.budget,
        list(prefs.cuisine),
        prefs.min_rating,
        len(prefs.additional_preferences),
        resolved_top_n,
        resolved_top_k,
    )

    load_started = time.perf_counter()
    frame = (
        restaurants
        if restaurants is not None
        else load_restaurants(
            Path(cache_path) if cache_path is not None else None,
        )
    )
    timings_ms["load_ms"] = round((time.perf_counter() - load_started) * 1000, 2)
    logger.info(
        "recommend.loaded rows=%s load_ms=%s",
        len(frame),
        timings_ms["load_ms"],
    )

    filter_started = time.perf_counter()
    filtered = filter_candidates(
        frame,
        prefs,
        top_n=resolved_top_n,
        budget_low_max=cfg.budget_low_max,
        budget_medium_max=cfg.budget_medium_max,
    )
    timings_ms["filter_ms"] = round((time.perf_counter() - filter_started) * 1000, 2)
    logger.info(
        "recommend.filtered rows_in=%s matched=%s candidates=%s relaxations=%s "
        "filter_ms=%s",
        filtered.rows_in,
        filtered.matched_count,
        len(filtered.candidates),
        list(filtered.relaxation_codes),
        timings_ms["filter_ms"],
    )

    if not filtered.candidates:
        timings_ms["rank_ms"] = 0.0
        timings_ms["total_ms"] = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "recommend.empty skipping_llm message=%r total_ms=%s",
            filtered.message,
            timings_ms["total_ms"],
        )
        return RecommendationResult(
            recommendations=(),
            summary=None,
            used_fallback=False,
            fallback_reason=None,
            message=filtered.message or None,
            relaxations=_relaxation_payload(filtered),
            location_suggestions=filtered.location_suggestions,
            matched_count=filtered.matched_count,
            candidates_sent=0,
            rows_in=filtered.rows_in,
            timings_ms=timings_ms,
        )

    rank_started = time.perf_counter()
    ranked = rank_candidates(
        prefs,
        filtered.candidates,
        top_k=resolved_top_k,
        client=client,
    )
    timings_ms["rank_ms"] = round((time.perf_counter() - rank_started) * 1000, 2)
    timings_ms["total_ms"] = round((time.perf_counter() - started) * 1000, 2)

    result = _attach_filter_context(ranked, filtered, timings_ms=timings_ms)
    logger.info(
        "recommend.done count=%s used_fallback=%s fallback_reason=%s "
        "rank_ms=%s total_ms=%s",
        len(result.recommendations),
        result.used_fallback,
        result.fallback_reason,
        timings_ms["rank_ms"],
        timings_ms["total_ms"],
    )
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Phase 4 recommend() pipeline against the local cache.",
    )
    parser.add_argument("--location", default="Banashankari")
    parser.add_argument("--budget", default="low")
    parser.add_argument("--cuisine", default="South Indian")
    parser.add_argument("--min-rating", type=float, default=4.0)
    parser.add_argument("--soft", default="family friendly")
    parser.add_argument("--top-n", type=int, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    return parser


def _format_result(result: RecommendationResult) -> str:
    lines = [
        f"message={result.message or '-'}",
        f"matched={result.matched_count} candidates_sent={result.candidates_sent} "
        f"rows_in={result.rows_in}",
        f"used_fallback={result.used_fallback} fallback_reason={result.fallback_reason}",
        f"timings_ms={result.timings_ms}",
    ]
    if result.relaxations:
        codes = ", ".join(item["code"] for item in result.relaxations)
        lines.append(f"relaxations={codes}")
    if result.summary:
        lines.append(f"summary={result.summary}")
    if not result.recommendations:
        lines.append("No recommendations.")
        return "\n".join(lines)
    for item in result.recommendations:
        lines.append(
            f"{item.rank}. {item.name} | {item.cuisine} | rating={item.rating} | "
            f"cost={item.estimated_cost}"
        )
        lines.append(f"   {item.explanation}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    args = _build_parser().parse_args(argv)
    try:
        result = recommend(
            {
                "location": args.location,
                "budget": args.budget,
                "cuisine": args.cuisine,
                "min_rating": args.min_rating,
                "additional_preferences": args.soft,
            },
            top_n=args.top_n,
            top_k=args.top_k,
        )
    except PreferenceValidationError as exc:
        print(f"Invalid preferences: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"recommend failed: {exc}")
        return 1
    print(_format_result(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
