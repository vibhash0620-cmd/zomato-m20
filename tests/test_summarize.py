"""Data-quality summary counts blanks as well as true nulls."""

import pandas as pd

from src.ingestion.summarize import quality_summary


def test_blank_strings_count_as_empty():
    frame = pd.DataFrame(
        {
            "name": ["A"],
            "name_display": ["A"],
            "location": ["Banashankari"],
            "city": ["Banashankari"],
            "listed_cities": [["Banashankari"]],
            "cuisines": [[]],
            "cuisines_display": [""],
            "rating": [pd.NA],
            "votes": [0],
            "cost_for_two": [pd.NA],
            "rest_type": ["Cafe"],
            "dish_liked": [""],
            "listed_in_type": ["Cafes"],
            "online_order": [False],
            "book_table": [False],
            "address": ["1 Road"],
            "url": ["https://example.com"],
            "review_snippet": [""],
            "menu_snippet": [""],
        }
    )
    summary = quality_summary(frame)
    rates = summary["null_or_empty_rates"]
    assert rates["dish_liked"] == 1.0
    assert rates["cuisines"] == 1.0
    assert rates["rating"] == 1.0
    assert rates["name"] == 0.0
    assert summary["votes_zero"] == 1
