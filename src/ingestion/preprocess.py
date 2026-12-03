"""Normalize the Zomato dataset into a filter-ready restaurant table."""

from __future__ import annotations

import math
import re
from collections import OrderedDict

import pandas as pd

SOURCE_COLUMNS = [
    "url",
    "address",
    "name",
    "online_order",
    "book_table",
    "rate",
    "votes",
    "location",
    "rest_type",
    "dish_liked",
    "cuisines",
    "approx_cost(for two people)",
    "reviews_list",
    "menu_item",
    "listed_in(type)",
    "listed_in(city)",
]

PROCESSED_COLUMNS = [
    "name",
    "name_display",
    "location",
    "city",
    "listed_cities",
    "cuisines",
    "cuisines_display",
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
    "review_snippet",
    "menu_snippet",
]

REVIEW_SNIPPET_LIMIT = 500
MENU_SNIPPET_LIMIT = 300

_RATING_RE = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*5", re.IGNORECASE)
_TRUE_VALUES = {"yes", "true", "1", "y"}
_EMPTY_SNIPPETS = {"", "[]", "null", "none"}


class IngestionError(RuntimeError):
    """Raised when the dataset cannot be loaded, validated, or cached."""


def validate_source_schema(frame: pd.DataFrame) -> None:
    missing = [column for column in SOURCE_COLUMNS if column not in frame.columns]
    if missing:
        raise IngestionError(
            "Dataset schema drift; missing columns: " + ", ".join(missing)
        )


def validate_processed_schema(frame: pd.DataFrame) -> None:
    missing = [column for column in PROCESSED_COLUMNS if column not in frame.columns]
    if missing:
        raise IngestionError(
            "Processed cache schema is invalid; missing columns: " + ", ".join(missing)
        )


def _missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, (list, dict, tuple)):
        return False
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return isinstance(missing, bool) and missing


def _as_text(value: object) -> str:
    if _missing(value):
        return ""
    text = str(value).replace("\x00", "").strip()
    if text.lower() == "nan":
        return ""
    return text


def parse_rating(value: object) -> float | None:
    """Parse Zomato `rate` values such as `4.1/5`. Unrated values become None."""
    text = _as_text(value)
    if not text or text.casefold() in {"-", "new", "none"}:
        return None
    match = _RATING_RE.search(text)
    if match:
        number = float(match.group(1))
    else:
        try:
            number = float(text)
        except ValueError:
            return None
    if math.isnan(number) or number < 0 or number > 5:
        return None
    return number


def parse_cost(value: object) -> int | None:
    """Parse `approx_cost(for two people)`, including thousands separators."""
    text = _as_text(value).replace(",", "").replace(" ", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if math.isnan(number) or number < 0:
        return None
    return int(round(number))


def parse_cuisines(value: object) -> tuple[list[str], list[str]]:
    """Return (lowercase match tokens, display labels). Empty input yields empty lists."""
    text = _as_text(value)
    if not text:
        return [], []
    match_tokens: list[str] = []
    display_labels: list[str] = []
    seen: set[str] = set()
    for part in text.split(","):
        label = " ".join(part.split())
        if not label:
            continue
        token = label.casefold()
        if token in seen:
            continue
        seen.add(token)
        match_tokens.append(token)
        display_labels.append(label)
    return match_tokens, display_labels


def parse_bool(value: object) -> bool:
    return _as_text(value).casefold() in _TRUE_VALUES


def parse_votes(value: object) -> int:
    text = _as_text(value).replace(",", "")
    if not text:
        return 0
    try:
        number = int(float(text))
    except ValueError:
        return 0
    return max(0, number)


def snippet(value: object, limit: int) -> str:
    text = " ".join(_as_text(value).split())
    if text.casefold() in _EMPTY_SNIPPETS:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def _identity_key(name: str, address: str, url: str) -> str:
    name_key = " ".join(name.casefold().split())
    address_key = " ".join(address.casefold().split())
    if address_key:
        return f"{name_key}|{address_key}"
    url_key = url.split("?", 1)[0].casefold().rstrip("/")
    return f"{name_key}|{url_key}"


def _row_from_source(raw: dict[str, object], index: int) -> dict[str, object]:
    name = _as_text(raw["name"])
    address = _as_text(raw["address"])
    url = _as_text(raw["url"])
    cuisines, cuisine_labels = parse_cuisines(raw["cuisines"])
    city = _as_text(raw["listed_in(city)"])
    listed_type = _as_text(raw["listed_in(type)"])
    return {
        "_index": index,
        "_key": _identity_key(name, address, url),
        "name": name,
        "name_display": " ".join(name.split()),
        "location": _as_text(raw["location"]),
        "city": city,
        "listed_cities": [city] if city else [],
        "cuisines": cuisines,
        "cuisine_labels": cuisine_labels,
        "cuisines_display": ", ".join(cuisine_labels),
        "rating": parse_rating(raw["rate"]),
        "votes": parse_votes(raw["votes"]),
        "cost_for_two": parse_cost(raw["approx_cost(for two people)"]),
        "rest_type": _as_text(raw["rest_type"]),
        "dish_liked": _as_text(raw["dish_liked"]),
        "listed_types": [listed_type] if listed_type else [],
        "listed_in_type": listed_type,
        "online_order": parse_bool(raw["online_order"]),
        "book_table": parse_bool(raw["book_table"]),
        "address": address,
        "url": url,
        "review_snippet": snippet(raw["reviews_list"], REVIEW_SNIPPET_LIMIT),
        "menu_snippet": snippet(raw["menu_item"], MENU_SNIPPET_LIMIT),
    }


def _collapse(rows: list[dict[str, object]]) -> dict[str, object]:
    ranked = sorted(
        rows,
        key=lambda row: (
            int(row["votes"]),
            row["rating"] if row["rating"] is not None else -1.0,
            -int(row["_index"]),
        ),
        reverse=True,
    )
    base = dict(ranked[0])
    cuisines: list[str] = []
    labels: list[str] = []
    seen: set[str] = set()
    cities: list[str] = []
    types: list[str] = []
    cost = None
    rating = None
    votes = 0
    online_order = False
    book_table = False
    dish_liked = ""

    for row in ranked:
        for token, label in zip(row["cuisines"], row["cuisine_labels"], strict=True):
            if token not in seen:
                seen.add(token)
                cuisines.append(token)
                labels.append(label)
        for city in row["listed_cities"]:
            if city not in cities:
                cities.append(city)
        for listed_type in row["listed_types"]:
            if listed_type not in types:
                types.append(listed_type)
        if cost is None and row["cost_for_two"] is not None:
            cost = row["cost_for_two"]
        if row["rating"] is not None and (rating is None or row["rating"] > rating):
            rating = row["rating"]
        votes = max(votes, int(row["votes"]))
        online_order = online_order or bool(row["online_order"])
        book_table = book_table or bool(row["book_table"])
        if len(str(row["dish_liked"])) > len(dish_liked):
            dish_liked = str(row["dish_liked"])

    base["cuisines"] = cuisines
    base["cuisine_labels"] = labels
    base["cuisines_display"] = ", ".join(labels)
    base["listed_cities"] = cities
    base["city"] = cities[0] if cities else ""
    base["listed_in_type"] = ", ".join(types)
    base["cost_for_two"] = cost
    base["rating"] = rating
    base["votes"] = votes
    base["online_order"] = online_order
    base["book_table"] = book_table
    base["dish_liked"] = dish_liked
    return base


def _dedupe(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: OrderedDict[str, list[dict[str, object]]] = OrderedDict()
    for row in rows:
        grouped.setdefault(str(row["_key"]), []).append(row)
    return [_collapse(group) for group in grouped.values()]


def _frame_from_rows(rows: list[dict[str, object]]) -> pd.DataFrame:
    records = [{column: row.get(column) for column in PROCESSED_COLUMNS} for row in rows]
    frame = pd.DataFrame.from_records(records, columns=PROCESSED_COLUMNS)
    frame["rating"] = pd.array(frame["rating"], dtype="Float64")
    frame["votes"] = pd.array(frame["votes"], dtype="Int64")
    frame["cost_for_two"] = pd.array(frame["cost_for_two"], dtype="Int64")
    frame["online_order"] = frame["online_order"].astype(bool)
    frame["book_table"] = frame["book_table"].astype(bool)
    return frame


def preprocess(frame: pd.DataFrame, *, dedupe: bool = True) -> pd.DataFrame:
    """Clean source rows and optionally collapse duplicate restaurant listings."""
    validate_source_schema(frame)
    subset = frame.loc[:, SOURCE_COLUMNS]
    rows = [
        _row_from_source(dict(zip(SOURCE_COLUMNS, values, strict=True)), index)
        for index, values in enumerate(subset.itertuples(index=False, name=None))
    ]
    if dedupe:
        rows = _dedupe(rows)
    processed = _frame_from_rows(rows)
    processed.attrs["rows_in"] = int(len(frame))
    processed.attrs["rows_out"] = int(len(processed))
    return processed
