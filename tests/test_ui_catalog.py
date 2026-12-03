"""Catalog dropdown helpers for the Streamlit UI."""

import pandas as pd

from src.ui.catalog import (
    cuisine_options,
    default_location_index,
    location_options,
)
from src.ui.formatting import cuisine_label, location_label


def test_location_options_include_any_citywide_and_localities():
    frame = pd.DataFrame(
        {
            "location": ["Banashankari", "BTM", "Banashankari", " Whitefield "],
        }
    )
    options = location_options(frame)
    assert options[0] == ""
    assert "Bangalore" in options
    assert "Bengaluru" in options
    assert "Banashankari" in options
    assert "BTM" in options
    assert "Whitefield" in options
    assert options.index("Bangalore") < options.index("Banashankari")


def test_cuisine_options_are_optional_and_deduped():
    frame = pd.DataFrame(
        {
            "cuisines_display": [
                "South Indian, Chinese",
                "Chinese",
                "North Indian",
                None,
            ]
        }
    )
    options = cuisine_options(frame)
    assert options[0] == ""
    assert options.count("Chinese") == 1
    assert "South Indian" in options
    assert "North Indian" in options


def test_default_location_and_labels():
    options = ("", "Bangalore", "Banashankari", "BTM")
    assert default_location_index(options) == 0
    assert default_location_index(options, preferred="BTM") == 3
    assert location_label("") == "Any location"
    assert location_label("BTM") == "BTM"
    assert cuisine_label("") == "Any cuisine (optional)"
    assert cuisine_label("Cafe") == "Cafe"
