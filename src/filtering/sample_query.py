"""Run a few preference queries against the processed restaurant cache.

Examples:
    python -m src.filtering.sample_query
    python -m src.filtering.sample_query --location Banashankari --budget low --cuisine "South Indian" --min-rating 4
"""

from __future__ import annotations

import argparse
import sys

from src.config import get_settings
from src.filtering.candidate_filter import FilterResult, filter_candidates
from src.ingestion.load_dataset import load_restaurants
from src.models.preferences import PreferenceValidationError, RestaurantCandidate, UserPreferences

SAMPLE_QUERIES: tuple[dict[str, object], ...] = (
    {
        "location": "Banashankari",
        "budget": "low",
        "cuisine": "South Indian",
        "min_rating": 4.0,
    },
    {
        "location": "Bangalore",
        "budget": "medium",
    },
    {
        "location": "Bnashankari",
        "budget": "low",
        "cuisine": "Thai",
        "min_rating": 4.8,
    },
)


def format_result(preferences: UserPreferences, result: FilterResult, *, show: int = 20) -> str:
    prefs = preferences.to_dict()
    cuisine = ", ".join(preferences.cuisine) or "-"
    lines = [
        (
            f"Query: location={prefs['location'] or '-'} "
            f"budget={prefs['budget'] or '-'} "
            f"cuisine={cuisine} "
            f"min_rating={prefs['min_rating']}"
        )
    ]
    if preferences.additional_preferences:
        lines.append(f"Soft preferences: {preferences.additional_preferences}")
    lines.append(
        f"Matched {result.matched_count} of {result.rows_in}; showing {len(result.candidates)}."
    )
    if result.message:
        lines.append(result.message)
    visible = result.candidates[:show]
    if not visible and not result.message:
        lines.append("No candidates.")
    for index, candidate in enumerate(visible, start=1):
        lines.append(_format_candidate(index, candidate))
    hidden = len(result.candidates) - len(visible)
    if hidden > 0:
        lines.append(f"... and {hidden} more.")
    return "\n".join(lines)


def _format_candidate(index: int, candidate: RestaurantCandidate) -> str:
    cuisines = ", ".join(candidate.cuisines) or "n/a"
    rating = "n/a" if candidate.rating is None else f"{candidate.rating:.1f}"
    cost = "n/a" if candidate.cost_for_two is None else str(candidate.cost_for_two)
    place = candidate.location or candidate.city or "n/a"
    return (
        f"{index}. {candidate.name} | {cuisines} | rating {rating} | "
        f"cost for two {cost} | {place} | {candidate.votes} votes"
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Filter restaurants from the processed Zomato cache.")
    parser.add_argument("--location", default=None)
    parser.add_argument("--budget", default=None)
    parser.add_argument("--cuisine", default=None)
    parser.add_argument("--min-rating", dest="min_rating", default=None)
    parser.add_argument("--preferences", default=None, help="Soft preferences. Not used as a hard filter.")
    parser.add_argument("--top-n", dest="top_n", type=int, default=None)
    return parser


def _queries_from_args(args: argparse.Namespace) -> list[dict[str, object]]:
    custom = any(
        value is not None
        for value in (args.location, args.budget, args.cuisine, args.min_rating, args.preferences)
    )
    if not custom:
        return [dict(item) for item in SAMPLE_QUERIES]
    query: dict[str, object] = {}
    if args.location:
        query["location"] = args.location
    if args.budget:
        query["budget"] = args.budget
    if args.cuisine:
        query["cuisine"] = args.cuisine
    if args.min_rating is not None:
        query["min_rating"] = args.min_rating
    if args.preferences:
        query["additional_preferences"] = args.preferences
    return [query]


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    top_n = args.top_n if args.top_n is not None else settings.top_n
    frame = load_restaurants()
    exit_code = 0
    blocks: list[str] = []
    for raw in _queries_from_args(args):
        try:
            preferences = UserPreferences(**raw)
            result = filter_candidates(
                frame,
                preferences,
                top_n=top_n,
                budget_low_max=settings.budget_low_max,
                budget_medium_max=settings.budget_medium_max,
            )
        except (PreferenceValidationError, ValueError) as exc:
            blocks.append(f"Query {raw}: {exc}")
            exit_code = 1
            continue
        blocks.append(format_result(preferences, result))
    print("\n\n".join(blocks))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
