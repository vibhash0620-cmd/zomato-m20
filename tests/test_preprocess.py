"""Parser and preprocessing edge cases (D-04 through D-14)."""

import math

import pandas as pd
import pytest

from src.ingestion.preprocess import (
    IngestionError,
    parse_bool,
    parse_cost,
    parse_cuisines,
    parse_rating,
    parse_votes,
    preprocess,
    snippet,
)

SOURCE = [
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


def _row(**overrides):
    base = {
        "url": "https://www.zomato.com/bangalore/example",
        "address": "1 Main Road",
        "name": "Example",
        "online_order": "Yes",
        "book_table": "No",
        "rate": "4.1/5",
        "votes": 10,
        "location": "Banashankari",
        "rest_type": "Casual Dining",
        "dish_liked": "Pasta",
        "cuisines": "North Indian, Chinese",
        "approx_cost(for two people)": "800",
        "reviews_list": "Tasty",
        "menu_item": "[]",
        "listed_in(type)": "Buffet",
        "listed_in(city)": "Banashankari",
    }
    base.update(overrides)
    return base


def test_parse_rating_known_shapes():
    assert parse_rating("4.1/5") == pytest.approx(4.1)
    assert parse_rating("  4.1 /5 ") == pytest.approx(4.1)
    assert parse_rating("4.1 / 5") == pytest.approx(4.1)
    assert parse_rating("NEW") is None
    assert parse_rating("-") is None
    assert parse_rating("") is None
    assert parse_rating(None) is None
    assert parse_rating(float("nan")) is None
    assert parse_rating("9/5") is None


def test_parse_cost_commas_and_blanks():
    assert parse_cost("1,200") == 1200
    assert parse_cost("800") == 800
    assert parse_cost("  1, 000 ") == 1000
    assert parse_cost(None) is None
    assert parse_cost("") is None
    assert parse_cost("abc") is None
    assert parse_cost(float("nan")) is None


def test_parse_cuisines_normalizes_and_keeps_display_labels():
    match, display = parse_cuisines("North Indian,  chinese")
    assert match == ["north indian", "chinese"]
    assert display == ["North Indian", "chinese"]
    assert parse_cuisines(None) == ([], [])
    assert parse_cuisines("") == ([], [])
    assert parse_cuisines(float("nan")) == ([], [])


def test_parse_bool_and_votes():
    assert parse_bool("Yes") is True
    assert parse_bool("No") is False
    assert parse_bool(None) is False
    assert parse_votes(0) == 0
    assert parse_votes("2,556") == 2556
    assert parse_votes(None) == 0


def test_snippet_truncates_long_text_and_drops_empty_menu():
    assert snippet("[]", 50) == ""
    assert snippet("x" * 20, 10) == "x" * 10 + "…"


def test_schema_drift_fails_fast():
    frame = pd.DataFrame([{"name": "Only"}])
    with pytest.raises(IngestionError, match="schema drift"):
        preprocess(frame)


def test_preprocess_null_rating_cost_and_votes_zero():
    frame = pd.DataFrame(
        [
            _row(
                name="CafÃ© Nova",
                rate="NEW",
                votes=0,
                cuisines=None,
                **{"approx_cost(for two people)": None},
            )
        ]
    )
    processed = preprocess(frame)
    row = processed.iloc[0]
    assert row["name"] == "CafÃ© Nova"
    assert pd.isna(row["rating"])
    assert pd.isna(row["cost_for_two"])
    assert row["votes"] == 0
    assert row["cuisines"] == []
    assert bool(row["online_order"]) is True
    assert bool(row["book_table"]) is False
    assert list(processed.columns) == SOURCE or "name" in processed.columns
    assert {"name", "location", "cuisines", "rating", "cost_for_two"} <= set(processed.columns)


def test_dedupe_collapses_same_name_and_address():
    frame = pd.DataFrame(
        [
            _row(
                votes=10,
                rate="3.5/5",
                **{"listed_in(type)": "Buffet", "listed_in(city)": "Banashankari"},
            ),
            _row(
                votes=80,
                rate="4.4/5",
                url="https://www.zomato.com/bangalore/example?context=abc",
                online_order="No",
                book_table="Yes",
                cuisines="Chinese, Italian",
                reviews_list="y" * 800,
                **{"listed_in(type)": "Cafes", "listed_in(city)": "Jayanagar"},
            ),
        ]
    )
    processed = preprocess(frame)
    assert len(processed) == 1
    row = processed.iloc[0]
    assert row["votes"] == 80
    assert row["rating"] == pytest.approx(4.4)
    assert row["listed_in_type"] == "Cafes, Buffet"
    assert list(row["listed_cities"]) == ["Jayanagar", "Banashankari"]
    assert "italian" in list(row["cuisines"])
    assert len(row["review_snippet"]) <= 501
    assert processed.attrs["rows_in"] == 2
    assert processed.attrs["rows_out"] == 1


def test_distinct_addresses_are_kept():
    frame = pd.DataFrame(
        [
            _row(name="Same", address="1 Road"),
            _row(name="Same", address="2 Road", url="https://www.zomato.com/bangalore/other"),
        ]
    )
    assert len(preprocess(frame)) == 2


def test_rating_whitespace_survives_frame_parse():
    frame = pd.DataFrame([_row(rate="4.1 /5", **{"approx_cost(for two people)": "1,200"})])
    row = preprocess(frame).iloc[0]
    assert row["rating"] == pytest.approx(4.1)
    assert row["cost_for_two"] == 1200
    assert math.isfinite(row["rating"])
