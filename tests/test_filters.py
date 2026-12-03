"""Fixture tests for hard filters, relaxation, and top-N ranking."""

import json
import logging

import numpy as np
import pandas as pd
import pytest

from src.filtering.candidate_filter import FilterError, filter_candidates
from src.filtering.sample_query import format_result
from src.models.preferences import UserPreferences


def row(**overrides):
    base = {
        "name": "Cafe",
        "name_display": "Cafe",
        "location": "Banashankari",
        "city": "Banashankari",
        "listed_cities": ["Banashankari"],
        "cuisines": ["south indian"],
        "cuisines_display": "South Indian",
        "rating": 4.2,
        "votes": 100,
        "cost_for_two": 300,
        "rest_type": "Casual Dining",
        "dish_liked": "Dosa",
        "listed_in_type": "Dine-out",
        "online_order": True,
        "book_table": False,
        "address": "1 Main Road, Bangalore",
        "url": "https://www.zomato.com/bangalore/cafe",
        "review_snippet": "SHOULD NOT ENTER PROMPT",
        "menu_snippet": "MENU BLOB",
    }
    base.update(overrides)
    return base


def table(*rows):
    return pd.DataFrame(list(rows))


def names(result):
    return [candidate.name for candidate in result.candidates]


def test_strict_location_cuisine_budget_and_rating():
    frame = table(
        row(name="Keep", name_display="Keep", rating=4.2, cost_for_two=300, votes=10),
        row(name="Other Area", name_display="Other Area", location="Indiranagar", city="Indiranagar", listed_cities=["Indiranagar"], rating=4.9, votes=999),
        row(name="Pricey", name_display="Pricey", cost_for_two=900, rating=4.8),
        row(name="Low Rated", name_display="Low Rated", rating=3.2),
    )
    result = filter_candidates(
        frame,
        UserPreferences(location=" banashankari ", budget="low", cuisine="south indian", min_rating=4),
    )
    assert names(result) == ["Keep"]
    assert result.relaxation_codes == ()
    assert result.message == ""
    assert result.matched_count == 1
    candidate = result.candidates[0]
    assert candidate.rating == pytest.approx(4.2)
    assert candidate.cost_for_two == 300
    assert candidate.cuisines == ("South Indian",)
    assert candidate.online_order is True
    assert candidate.book_table is False


def test_budget_boundaries_and_null_cost_stay_on_the_documented_side():
    frame = table(
        row(name="LowEdge", name_display="LowEdge", cost_for_two=400, votes=1),
        row(name="MedLow", name_display="MedLow", cost_for_two=401, votes=1),
        row(name="MedHigh", name_display="MedHigh", cost_for_two=800, votes=1),
        row(name="HighEdge", name_display="HighEdge", cost_for_two=801, votes=1),
        row(name="Unknown", name_display="Unknown", cost_for_two=None, votes=1),
    )
    low = filter_candidates(frame, UserPreferences(location="Banashankari", budget="low"))
    medium = filter_candidates(frame, UserPreferences(location="Banashankari", budget="medium"))
    high = filter_candidates(frame, UserPreferences(location="Banashankari", budget="high"))
    assert names(low) == ["LowEdge"]
    assert set(names(medium)) == {"MedLow", "MedHigh"}
    assert names(high) == ["HighEdge"]
    assert low.relaxation_codes == medium.relaxation_codes == high.relaxation_codes == ()


def test_null_cost_is_excluded_until_the_budget_filter_is_gone():
    frame = table(
        row(name="Mid", name_display="Mid", cost_for_two=600),
        row(name="Unknown", name_display="Unknown", cost_for_two=None, votes=5),
    )
    widened = filter_candidates(frame, UserPreferences(location="Banashankari", budget="low"))
    assert names(widened) == ["Mid"]
    assert widened.relaxation_codes == ("budget_widened",)

    only_unknown = filter_candidates(
        table(row(name="Unknown", name_display="Unknown", cost_for_two=None)),
        UserPreferences(location="Banashankari", budget="low"),
    )
    assert names(only_unknown) == ["Unknown"]
    assert only_unknown.relaxation_codes == ("budget_dropped",)
    assert "budget removed" in only_unknown.message


def test_null_rating_never_passes_a_threshold():
    frame = table(
        row(name="Rated", name_display="Rated", rating=4.0),
        row(name="New", name_display="New", rating=None, votes=5000),
    )
    result = filter_candidates(frame, UserPreferences(location="Banashankari", min_rating=0))
    assert names(result) == ["Rated"]
    assert result.relaxation_codes == ()

    only_new = filter_candidates(
        table(row(name="New", name_display="New", rating=None)),
        UserPreferences(location="Banashankari", min_rating=0),
    )
    assert only_new.candidates == ()
    assert "Minimum rating stayed in place." in only_new.message


def test_default_min_rating_keeps_3_5_and_above():
    frame = table(
        row(name="Just", name_display="Just", rating=3.5, votes=1),
        row(name="Below", name_display="Below", rating=3.4, votes=50),
    )
    result = filter_candidates(frame, UserPreferences(budget="low"))
    assert names(result) == ["Just"]


def test_cuisine_phrase_is_or_and_does_not_over_match():
    frame = table(
        row(name="North", name_display="North", cuisines=["north indian"], cuisines_display="North Indian"),
        row(name="Plain", name_display="Plain", cuisines=["indian"], cuisines_display="Indian"),
        row(name="Chinese", name_display="Chinese", cuisines=["chinese"], cuisines_display="Chinese"),
        row(name="Empty", name_display="Empty", cuisines=[], cuisines_display=""),
    )
    indian = filter_candidates(frame, UserPreferences(location="Banashankari", cuisine="Indian"))
    assert set(names(indian)) == {"North", "Plain"}
    specific = filter_candidates(frame, UserPreferences(location="Banashankari", cuisine="North Indian"))
    assert names(specific) == ["North"]
    either = filter_candidates(frame, UserPreferences(location="Banashankari", cuisine="Italian, Chinese"))
    assert names(either) == ["Chinese"]
    south = table(row(name="South", name_display="South", cuisines=["south indian"], cuisines_display="South Indian"))
    assert names(filter_candidates(south, UserPreferences(location="Banashankari", cuisine="SOUTH INDIAN"))) == ["South"]


def test_location_matches_locality_city_or_listed_city_not_address():
    frame = table(
        row(name="Locality", name_display="Locality", location="Indiranagar", city="Indiranagar", listed_cities=["Indiranagar"]),
        row(name="City", name_display="City", location="BTM", city="Jayanagar", listed_cities=["Jayanagar"]),
        row(
            name="Listed",
            name_display="Listed",
            location="HSR",
            city="HSR",
            listed_cities=["HSR", "Bommanahalli"],
        ),
        row(
            name="Address Only",
            name_display="Address Only",
            location="Whitefield",
            city="Whitefield",
            listed_cities=["Whitefield"],
            address="12 BTM Layout, Bangalore",
        ),
    )
    assert names(filter_candidates(frame, UserPreferences(cuisine="South Indian", location="Indiranagar"))) == ["Locality"]
    assert names(filter_candidates(frame, UserPreferences(cuisine="South Indian", location="Jayanagar"))) == ["City"]
    assert names(filter_candidates(frame, UserPreferences(cuisine="South Indian", location="Bommanahalli"))) == ["Listed"]
    assert names(filter_candidates(frame, UserPreferences(cuisine="South Indian", location="BTM"))) == ["City"]
    assert "Address Only" not in names(filter_candidates(frame, UserPreferences(cuisine="South Indian", location="BTM")))


def test_bangalore_matches_the_whole_catalog_and_a_locality_does_not():
    frame = table(
        row(name="South", name_display="South", location="Banashankari", city="Banashankari", listed_cities=["Banashankari"]),
        row(name="East", name_display="East", location="East Bangalore", city="East Bangalore", listed_cities=["East Bangalore"]),
    )
    broad = filter_candidates(frame, UserPreferences(location="Bengaluru", budget="low"))
    assert set(names(broad)) == {"South", "East"}
    assert broad.location_suggestions == ()
    assert broad.message == ""
    east = filter_candidates(frame, UserPreferences(location="East Bangalore", budget="low"))
    assert names(east) == ["East"]


def test_koramangala_matches_numbered_blocks():
    frame = table(
        row(name="Block", name_display="Block", location="Koramangala 5th Block", city="Koramangala 5th Block", listed_cities=["Koramangala 5th Block"]),
        row(name="Other", name_display="Other", location="Jayanagar", city="Jayanagar", listed_cities=["Jayanagar"]),
    )
    result = filter_candidates(frame, UserPreferences(location="Koramangala", budget="low"))
    assert names(result) == ["Block"]
    assert result.location_suggestions == ()


def test_typo_drops_only_location_and_suggests_a_close_name():
    frame = table(
        row(name="Real", name_display="Real", location="Banashankari", city="Banashankari", listed_cities=["Banashankari"], cost_for_two=250),
        row(name="Far", name_display="Far", location="Jayanagar", city="Jayanagar", listed_cities=["Jayanagar"], cost_for_two=250, cuisines=["chinese"], cuisines_display="Chinese"),
    )
    result = filter_candidates(
        frame,
        UserPreferences(location="Bnashankari", budget="low", cuisine="South Indian"),
    )
    assert names(result) == ["Real"]
    assert result.relaxation_codes == ("location_dropped",)
    assert "Banashankari" in result.location_suggestions
    assert "Similar names" in result.message
    assert "Showing matches after relaxing" in result.message


def test_location_is_relaxed_before_cuisine():
    frame = table(
        row(name="Nearby", name_display="Nearby", cuisines=["south indian"], cuisines_display="South Indian", cost_for_two=250),
        row(
            name="Elsewhere",
            name_display="Elsewhere",
            location="Indiranagar",
            city="Indiranagar",
            listed_cities=["Indiranagar"],
            cuisines=["thai"],
            cuisines_display="Thai",
            cost_for_two=250,
        ),
    )
    found_elsewhere = filter_candidates(
        frame,
        UserPreferences(location="Banashankari", budget="low", cuisine="Thai"),
    )
    assert names(found_elsewhere) == ["Elsewhere"]
    assert found_elsewhere.relaxation_codes == ("location_dropped",)

    only_nearby = filter_candidates(
        table(row(name="Nearby", name_display="Nearby", cuisines=["south indian"], cuisines_display="South Indian", cost_for_two=250)),
        UserPreferences(location="Banashankari", budget="low", cuisine="Thai"),
    )
    assert names(only_nearby) == ["Nearby"]
    assert only_nearby.relaxation_codes == ("cuisine_dropped",)
    assert only_nearby.location_suggestions == ()


def test_conflicting_budget_widens_before_dropping_other_constraints():
    frame = table(
        row(name="Spendy", name_display="Spendy", cost_for_two=700, rating=4.6),
        row(name="Cheap Elsewhere", name_display="Cheap Elsewhere", location="Indiranagar", city="Indiranagar", listed_cities=["Indiranagar"], cost_for_two=200, rating=4.9),
    )
    result = filter_candidates(
        frame,
        UserPreferences(location="Banashankari", budget="low", cuisine="South Indian", min_rating=4),
    )
    assert names(result) == ["Spendy"]
    assert result.relaxation_codes == ("budget_widened",)


def test_rating_is_not_relaxed_when_every_other_constraint_is():
    frame = table(row(name="Okay", name_display="Okay", rating=3.0, cost_for_two=2000, cuisines=["thai"], cuisines_display="Thai"))
    result = filter_candidates(
        frame,
        UserPreferences(location="No Such Place", budget="low", cuisine="South Indian", min_rating=4),
    )
    assert result.candidates == ()
    assert result.relaxation_codes == ("budget_dropped", "location_dropped", "cuisine_dropped")
    assert "minimum rating 4" in result.message
    assert "Minimum rating stayed in place." in result.message


def test_single_candidate_and_empty_table():
    one = filter_candidates(table(row(name="Only", name_display="Only")), UserPreferences(location="Banashankari"))
    assert names(one) == ["Only"]
    empty = filter_candidates(table().reindex(columns=["name", "location", "cuisines", "rating", "votes", "cost_for_two"]), UserPreferences(budget="high"))
    assert empty.candidates == ()
    assert empty.rows_in == 0
    assert empty.matched_count == 0


def test_top_n_orders_by_rating_votes_then_name():
    frame = table(
        row(name="Zebra", name_display="Zebra", rating=4.5, votes=10, url="https://z.example/b"),
        row(name="Alpha", name_display="Alpha", rating=4.5, votes=10, url="https://z.example/a"),
        row(name="Popular", name_display="Popular", rating=4.5, votes=50, url="https://z.example/p"),
        row(name="Best", name_display="Best", rating=4.9, votes=1, url="https://z.example/best"),
        row(name="Quiet", name_display="Quiet", rating=4.4, votes=0, url="https://z.example/q"),
    )
    ranked = filter_candidates(frame, UserPreferences(location="Banashankari"), top_n=10)
    assert names(ranked) == ["Best", "Popular", "Alpha", "Zebra", "Quiet"]
    truncated = filter_candidates(frame, UserPreferences(location="Banashankari"), top_n=2)
    assert names(truncated) == ["Best", "Popular"]
    assert truncated.matched_count == 5
    assert len(truncated.candidates) == 2


def test_custom_budget_thresholds():
    frame = table(
        row(name="Tiny", name_display="Tiny", cost_for_two=50),
        row(name="Middle", name_display="Middle", cost_for_two=150),
    )
    strict = filter_candidates(
        frame,
        UserPreferences(location="Banashankari", budget="low"),
        budget_low_max=100,
        budget_medium_max=200,
    )
    assert names(strict) == ["Tiny"]
    widened = filter_candidates(
        table(row(name="Middle", name_display="Middle", cost_for_two=150)),
        UserPreferences(location="Banashankari", budget="low"),
        budget_low_max=100,
        budget_medium_max=200,
    )
    assert names(widened) == ["Middle"]
    assert widened.relaxation_codes == ("budget_widened",)


def test_numpy_cells_and_missing_numbers_match_the_processed_cache_shape():
    frame = table(
        row(
            name="Listed BTM",
            name_display="Listed BTM",
            location="HSR",
            city="HSR",
            listed_cities=np.array(["HSR", "BTM"]),
            cuisines=np.array(["chinese", "north indian"]),
            cuisines_display="Chinese, North Indian",
            rating=4.4,
            votes=12,
            cost_for_two=350,
            online_order="Yes",
            book_table="No",
        ),
        row(
            name="Unrated",
            name_display="Unrated",
            location="BTM",
            city="BTM",
            listed_cities=np.array(["BTM"]),
            cuisines=np.array(["chinese"]),
            cuisines_display="Chinese",
            rating=pd.NA,
            votes=pd.NA,
            cost_for_two=pd.NA,
        ),
    )
    result = filter_candidates(frame, UserPreferences(location="BTM", budget="low", cuisine="North Indian"))
    assert names(result) == ["Listed BTM"]
    assert result.candidates[0].online_order is True
    assert result.candidates[0].book_table is False
    assert result.candidates[0].votes == 12
    assert result.candidates[0].cuisines == ("Chinese", "North Indian")


def test_prompt_payload_is_compact_and_json_ready():
    long_dish = "Biryani " * 40
    frame = table(
        row(
            name="Quoted",
            name_display='Cafe "Quoted"',
            dish_liked=long_dish,
            url="https://www.zomato.com/bangalore/quoted?context=secret",
            review_snippet="SHOULD NOT ENTER PROMPT " * 30,
        )
    )
    result = filter_candidates(frame, UserPreferences(location="Banashankari"))
    payload = result.prompt_payload()
    encoded = json.dumps(payload)
    assert "SHOULD NOT ENTER PROMPT" not in encoded
    assert "MENU BLOB" not in encoded
    assert "context=secret" not in encoded
    assert payload[0]["url"] == "https://www.zomato.com/bangalore/quoted"
    assert len(payload[0]["dish_liked"]) <= 180
    assert payload[0]["dish_liked"].endswith("…")
    assert set(payload[0]) <= {
        "name",
        "location",
        "city",
        "cuisines",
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
    }


def test_missing_columns_and_bad_settings_fail_clearly():
    with pytest.raises(FilterError, match="missing columns"):
        filter_candidates(pd.DataFrame({"name": ["A"]}), UserPreferences(budget="low"))
    with pytest.raises(FilterError, match="top_n"):
        filter_candidates(table(row()), UserPreferences(budget="low"), top_n=0)
    with pytest.raises(FilterError, match="Budget thresholds"):
        filter_candidates(table(row()), UserPreferences(budget="low"), budget_low_max=800, budget_medium_max=400)
    with pytest.raises(TypeError):
        filter_candidates(table(row()), {"budget": "low"})


def test_filter_logs_counts(caplog):
    frame = table(row(name="Keep", name_display="Keep"), row(name="Skip", name_display="Skip", location="HSR", city="HSR", listed_cities=["HSR"]))
    with caplog.at_level(logging.INFO, logger="src.filtering.candidate_filter"):
        result = filter_candidates(frame, UserPreferences(location="Banashankari"))
    assert result.rows_in == 2
    assert result.matched_count == 1
    assert "rows_in=2" in caplog.text
    assert "matched=1" in caplog.text
    assert "returned=1" in caplog.text


def test_sample_query_formatter_includes_relaxation_message():
    frame = table(row(name="Real", name_display="Real", cost_for_two=250))
    prefs = UserPreferences(location="Bnashankari", budget="low")
    result = filter_candidates(frame, prefs)
    text = format_result(prefs, result)
    assert "Real" in text
    assert "Bnashankari" in text
    assert "Matched 1" in text
