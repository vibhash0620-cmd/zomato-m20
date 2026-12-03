"""Turn validated preferences into a bounded, pre-ranked candidate list.

Hard filters (all must pass):

- Location matches ``location``, ``city``, or ``listed_cities`` (case-insensitive).
  ``Bangalore`` and ``Bengaluru`` match the whole catalog, because this dataset
  is a Bangalore catalog and ``listed_in(city)`` stores localities.
- Cuisine matches if any requested phrase equals a cuisine token or appears as
  a whole phrase inside it. ``Indian`` matches ``North Indian``. Several
  requested cuisines are OR. Matching is case-insensitive.
- Budget bands use inclusive edges: low ``<= low_max``, medium
  ``low_max < cost <= medium_max``, high ``> medium_max``.
- Rating must be present and ``>= min_rating``. Null ratings never pass.

Null cost never passes a budget band. Rows with no cuisine tokens never pass
an active cuisine filter. Address text is not a location field.

When nothing matches, try looser queries and stop at the first one that has rows.
Budget gives way first, then location, then cuisine. A later change does not keep
an earlier one when the tighter value still works. A misspelled locality can drop
location and keep the original budget. The result lists only the relaxations used
for the rows that are returned.

1. Widen budget one step (low adds medium, high adds medium, medium becomes any cost).
2. Drop budget. Null costs can remain only after budget is removed.
3. Drop location, then retry the budget from its original band outward.
   The catalog has no coordinates, so dropping location stands in for "nearby".
4. Drop cuisine, and retry location and budget from tight to loose.

``min_rating`` is never relaxed. Survivors are ordered by rating, then votes,
then name, then url, and cut to ``top_n``.
"""

from __future__ import annotations

import difflib
import logging
import math
from dataclasses import dataclass

import pandas as pd

from src.models.preferences import RestaurantCandidate, UserPreferences, match_key

logger = logging.getLogger(__name__)

DEFAULT_TOP_N = 20
DEFAULT_BUDGET_LOW_MAX = 400
DEFAULT_BUDGET_MEDIUM_MAX = 800

CITY_WIDE_QUERIES = frozenset(
    {"bangalore", "bengaluru", "bangalore urban", "bengaluru urban"}
)
_MIN_CONTAINMENT = 3
_SUGGESTION_LIMIT = 5
_SUGGESTION_CUTOFF = 0.6

CORE_COLUMNS = ("name", "location", "cuisines", "rating", "votes", "cost_for_two")


class FilterError(ValueError):
    """Raised when the restaurant table or filter settings cannot be applied."""


@dataclass(frozen=True)
class AppliedRelaxation:
    """One constraint change that was required before any row matched."""

    code: str
    detail: str


@dataclass(frozen=True)
class FilterResult:
    """Candidates plus the notes a caller should show beside them."""

    candidates: tuple[RestaurantCandidate, ...]
    matched_count: int
    rows_in: int
    relaxations: tuple[AppliedRelaxation, ...]
    location_suggestions: tuple[str, ...]
    message: str

    @property
    def relaxation_codes(self) -> tuple[str, ...]:
        return tuple(item.code for item in self.relaxations)

    def prompt_payload(self) -> list[dict[str, object]]:
        return [candidate.to_prompt_dict() for candidate in self.candidates]


@dataclass(frozen=True)
class _Step:
    use_location: bool
    use_cuisine: bool
    budget_mode: str | None
    relaxations: tuple[AppliedRelaxation, ...] = ()


@dataclass(frozen=True)
class _Row:
    record: dict[str, object]
    place_labels: tuple[tuple[str, str], ...]
    cuisine_keys: tuple[str, ...]
    rating: float | None
    votes: int
    cost: int | None
    index: int


def filter_candidates(
    restaurants: pd.DataFrame,
    preferences: UserPreferences,
    *,
    top_n: int = DEFAULT_TOP_N,
    budget_low_max: int = DEFAULT_BUDGET_LOW_MAX,
    budget_medium_max: int = DEFAULT_BUDGET_MEDIUM_MAX,
) -> FilterResult:
    """Filter, relax if needed, pre-rank, and truncate to ``top_n``."""
    if not isinstance(preferences, UserPreferences):
        raise TypeError(
            "preferences must be a UserPreferences value. "
            "Construct UserPreferences(...) so the inputs are validated first."
        )
    _validate_settings(top_n, budget_low_max, budget_medium_max)
    if not isinstance(restaurants, pd.DataFrame):
        raise FilterError("restaurants must be a pandas DataFrame of processed restaurants.")
    missing = [column for column in CORE_COLUMNS if column not in restaurants.columns]
    if missing:
        raise FilterError("Restaurant table is missing columns: " + ", ".join(missing))

    rows = [
        _prepare(record, index)
        for index, record in enumerate(restaurants.to_dict(orient="records"))
    ]
    locality = _locality_query(preferences.location)
    suggestions = _suggestions(locality, rows)
    cuisine_keys = tuple(match_key(phrase) for phrase in preferences.cuisine)
    steps = _plan(
        has_locality=bool(locality),
        has_cuisine=bool(cuisine_keys),
        budget=preferences.budget,
        budget_low_max=budget_low_max,
        budget_medium_max=budget_medium_max,
    )

    chosen: list[_Row] = []
    relaxations: tuple[AppliedRelaxation, ...] = ()
    for step in steps:
        chosen = _select(
            rows,
            step,
            locality=locality,
            cuisine_keys=cuisine_keys,
            min_rating=preferences.min_rating,
            budget_low_max=budget_low_max,
            budget_medium_max=budget_medium_max,
        )
        if chosen:
            relaxations = step.relaxations
            break
    else:
        relaxations = steps[-1].relaxations if steps else ()

    chosen.sort(key=_sort_key)
    selected = tuple(_to_candidate(row) for row in chosen[:top_n])
    message = _message(
        returned=len(selected),
        min_rating=preferences.min_rating,
        location=preferences.location,
        relaxations=relaxations,
        suggestions=suggestions,
    )
    logger.info(
        "candidate filter rows_in=%s matched=%s returned=%s relaxations=%s suggestions=%s",
        len(rows),
        len(chosen),
        len(selected),
        [item.code for item in relaxations],
        list(suggestions),
    )
    return FilterResult(
        candidates=selected,
        matched_count=len(chosen),
        rows_in=len(rows),
        relaxations=relaxations,
        location_suggestions=suggestions,
        message=message,
    )


def _validate_settings(top_n: int, budget_low_max: int, budget_medium_max: int) -> None:
    if isinstance(top_n, bool) or not isinstance(top_n, int) or top_n < 1:
        raise FilterError("top_n must be an integer of at least 1.")
    if (
        isinstance(budget_low_max, bool)
        or isinstance(budget_medium_max, bool)
        or not isinstance(budget_low_max, int)
        or not isinstance(budget_medium_max, int)
        or budget_low_max < 0
        or budget_medium_max <= budget_low_max
    ):
        raise FilterError("Budget thresholds must satisfy 0 <= budget_low_max < budget_medium_max.")


def _locality_query(location: str) -> str:
    if location and match_key(location) not in CITY_WIDE_QUERIES:
        return location
    return ""


def _budget_levels(
    budget: str | None,
    budget_low_max: int,
    budget_medium_max: int,
) -> list[tuple[str | None, AppliedRelaxation | None]]:
    if budget is None:
        return [(None, None)]
    if budget == "low":
        return [
            ("low", None),
            (
                "low_medium",
                AppliedRelaxation(
                    "budget_widened",
                    f"budget widened from low to include medium (cost for two <= {budget_medium_max})",
                ),
            ),
            (None, AppliedRelaxation("budget_dropped", "budget removed")),
        ]
    if budget == "high":
        return [
            ("high", None),
            (
                "medium_high",
                AppliedRelaxation(
                    "budget_widened",
                    f"budget widened from high to include medium (cost for two > {budget_low_max})",
                ),
            ),
            (None, AppliedRelaxation("budget_dropped", "budget removed")),
        ]
    if budget == "medium":
        return [
            ("medium", None),
            (None, AppliedRelaxation("budget_widened", "budget widened from medium to any cost")),
        ]
    raise FilterError(f"Unknown budget: {budget}")


def _plan(
    *,
    has_locality: bool,
    has_cuisine: bool,
    budget: str | None,
    budget_low_max: int,
    budget_medium_max: int,
) -> list[_Step]:
    """Least-change order: loosen budget, then location, then cuisine."""
    location_note = AppliedRelaxation(
        "location_dropped",
        "location removed because the catalog has no nearby-area coordinates",
    )
    cuisine_note = AppliedRelaxation("cuisine_dropped", "cuisine removed")
    steps: list[_Step] = []
    seen: set[tuple[bool, bool, str | None]] = set()
    for drop_cuisine in (False, True) if has_cuisine else (False,):
        for drop_location in (False, True) if has_locality else (False,):
            for budget_mode, budget_note in _budget_levels(budget, budget_low_max, budget_medium_max):
                use_location = has_locality and not drop_location
                use_cuisine = has_cuisine and not drop_cuisine
                identity = (use_location, use_cuisine, budget_mode)
                if identity in seen:
                    continue
                seen.add(identity)
                notes: list[AppliedRelaxation] = []
                if budget_note is not None:
                    notes.append(budget_note)
                if drop_location:
                    notes.append(location_note)
                if drop_cuisine:
                    notes.append(cuisine_note)
                steps.append(_Step(use_location, use_cuisine, budget_mode, tuple(notes)))
    return steps


def _select(
    rows: list[_Row],
    step: _Step,
    *,
    locality: str,
    cuisine_keys: tuple[str, ...],
    min_rating: float,
    budget_low_max: int,
    budget_medium_max: int,
) -> list[_Row]:
    locality_key = match_key(locality) if step.use_location else ""
    return [
        row
        for row in rows
        if _matches(
            row,
            step,
            locality_key=locality_key,
            cuisine_keys=cuisine_keys,
            min_rating=min_rating,
            budget_low_max=budget_low_max,
            budget_medium_max=budget_medium_max,
        )
    ]


def _matches(
    row: _Row,
    step: _Step,
    *,
    locality_key: str,
    cuisine_keys: tuple[str, ...],
    min_rating: float,
    budget_low_max: int,
    budget_medium_max: int,
) -> bool:
    if row.rating is None or row.rating < min_rating:
        return False
    if step.use_location and not any(
        _place_match(locality_key, place_key) for place_key, _label in row.place_labels
    ):
        return False
    if step.use_cuisine and not _cuisine_matches(cuisine_keys, row.cuisine_keys):
        return False
    return _cost_matches(row.cost, step.budget_mode, budget_low_max, budget_medium_max)


def _cost_matches(
    cost: int | None,
    budget_mode: str | None,
    budget_low_max: int,
    budget_medium_max: int,
) -> bool:
    if budget_mode is None:
        return True
    if cost is None:
        return False
    if budget_mode == "low":
        return cost <= budget_low_max
    if budget_mode == "medium":
        return budget_low_max < cost <= budget_medium_max
    if budget_mode == "high":
        return cost > budget_medium_max
    if budget_mode == "low_medium":
        return cost <= budget_medium_max
    if budget_mode == "medium_high":
        return cost > budget_low_max
    raise FilterError(f"Unknown budget mode: {budget_mode}")


def _cuisine_matches(requested: tuple[str, ...], tokens: tuple[str, ...]) -> bool:
    if not requested:
        return True
    if not tokens:
        return False
    for phrase in requested:
        for token in tokens:
            if phrase == token or f" {phrase} " in f" {token} ":
                return True
    return False


def _place_match(query_key: str, place_key: str) -> bool:
    if not query_key or not place_key:
        return False
    if query_key == place_key:
        return True
    if len(query_key) >= _MIN_CONTAINMENT and (
        place_key.startswith(query_key + " ") or f" {query_key} " in f" {place_key} "
    ):
        return True
    if len(place_key) >= _MIN_CONTAINMENT and (
        query_key.startswith(place_key + " ") or f" {place_key} " in f" {query_key} "
    ):
        return True
    return False


def _suggestions(locality: str, rows: list[_Row]) -> tuple[str, ...]:
    if not locality:
        return ()
    query_key = match_key(locality)
    catalog: dict[str, str] = {}
    for row in rows:
        for place_key, label in row.place_labels:
            catalog.setdefault(place_key, label)
    if any(_place_match(query_key, place_key) for place_key in catalog):
        return ()
    close = difflib.get_close_matches(
        query_key,
        list(catalog),
        n=_SUGGESTION_LIMIT,
        cutoff=_SUGGESTION_CUTOFF,
    )
    return tuple(catalog[key] for key in close)


def _message(
    *,
    returned: int,
    min_rating: float,
    location: str,
    relaxations: tuple[AppliedRelaxation, ...],
    suggestions: tuple[str, ...],
) -> str:
    parts: list[str] = []
    if suggestions:
        names = ", ".join(suggestions)
        parts.append(f"No locality matched {location!r}. Similar names: {names}.")
    if returned == 0:
        parts.append(f"No restaurants matched with minimum rating {_format_rating(min_rating)}.")
        if relaxations:
            tried = "; ".join(item.detail for item in relaxations)
            parts.append(f"Relaxations tried: {tried}.")
        else:
            parts.append("No broader location, cuisine, or budget was available to try.")
        parts.append("Minimum rating stayed in place.")
    elif relaxations:
        notes = "; ".join(item.detail for item in relaxations)
        parts.append(f"Showing matches after relaxing: {notes}.")
    return " ".join(parts)


def _format_rating(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _sort_key(row: _Row) -> tuple[float, int, str, str, int]:
    rating = row.rating if row.rating is not None else -1.0
    record = row.record
    name = (_text(record.get("name_display")) or _text(record.get("name"))).casefold()
    url = _text(record.get("url")).casefold()
    return (-rating, -row.votes, name, url, row.index)


def _prepare(record: dict[str, object], index: int) -> _Row:
    places = _place_labels(record)
    tokens = _cuisine_tokens(record)
    return _Row(
        record=record,
        place_labels=tuple(places),
        cuisine_keys=tuple(match_key(token) for token in tokens if match_key(token)),
        rating=_as_optional_float(record.get("rating")),
        votes=_as_votes(record.get("votes")),
        cost=_as_optional_int(record.get("cost_for_two")),
        index=index,
    )


def _place_labels(record: dict[str, object]) -> list[tuple[str, str]]:
    raw_places: list[str] = []
    for field in ("location", "city"):
        text = _text(record.get(field))
        if text:
            raw_places.append(text)
    raw_places.extend(_as_str_list(record.get("listed_cities")))
    labels: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw in raw_places:
        label = " ".join(raw.split())
        key = match_key(label)
        if not key or key in seen:
            continue
        seen.add(key)
        labels.append((key, label))
    return labels


def _cuisine_tokens(record: dict[str, object]) -> list[str]:
    tokens = _as_str_list(record.get("cuisines"))
    if tokens:
        return tokens
    display = record.get("cuisines_display")
    if isinstance(display, str) and display.strip():
        return [part.strip() for part in display.split(",") if part.strip()]
    return []


def _to_candidate(row: _Row) -> RestaurantCandidate:
    record = row.record
    return RestaurantCandidate(
        name=_text(record.get("name_display")) or _text(record.get("name")),
        location=_text(record.get("location")),
        city=_text(record.get("city")),
        cuisines=_display_cuisines(record),
        rating=row.rating,
        votes=row.votes,
        cost_for_two=row.cost,
        rest_type=_text(record.get("rest_type")),
        dish_liked=_text(record.get("dish_liked")),
        listed_in_type=_text(record.get("listed_in_type")),
        online_order=_as_bool(record.get("online_order")),
        book_table=_as_bool(record.get("book_table")),
        address=_text(record.get("address")),
        url=_text(record.get("url")),
    )


def _display_cuisines(record: dict[str, object]) -> tuple[str, ...]:
    display = record.get("cuisines_display")
    if isinstance(display, str) and display.strip():
        labels = [" ".join(part.split()) for part in display.split(",") if part.strip()]
        if labels:
            return tuple(labels)
    return tuple(_cuisine_tokens(record))


def _as_str_list(value: object) -> list[str]:
    if value is None or isinstance(value, (str, bytes, bool, int, float)):
        if isinstance(value, str):
            text = value.strip()
            return [text] if text else []
        return []
    items: object
    if hasattr(value, "tolist"):
        items = value.tolist()
    elif isinstance(value, (list, tuple)):
        items = value
    elif _is_missing(value):
        return []
    else:
        return []
    if items is None:
        return []
    if isinstance(items, str):
        text = items.strip()
        return [text] if text else []
    try:
        sequence = list(items)  # type: ignore[arg-type]
    except TypeError:
        return []
    result: list[str] = []
    for item in sequence:
        if item is None or isinstance(item, (bytes, bool)):
            continue
        if not isinstance(item, str) and _is_missing(item):
            continue
        text = str(item).strip()
        if text and text.casefold() != "nan":
            result.append(text)
    return result


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, (str, bytes, bool, int)):
        return False
    if isinstance(value, float):
        return math.isnan(value)
    if isinstance(value, (list, tuple, dict, set)):
        return False
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return isinstance(missing, bool) and missing


def _as_optional_float(value: object) -> float | None:
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    elif isinstance(value, bool) or _is_missing(value):
        return None
    else:
        try:
            number = float(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _as_optional_int(value: object) -> int | None:
    number = _as_optional_float(value)
    if number is None or number < 0:
        return None
    return int(round(number))


def _as_votes(value: object) -> int:
    number = _as_optional_int(value)
    return 0 if number is None else number


def _as_bool(value: object) -> bool:
    if isinstance(value, str):
        return value.strip().casefold() in {"yes", "true", "1", "y"}
    if _is_missing(value):
        return False
    return bool(value)


def _text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""
