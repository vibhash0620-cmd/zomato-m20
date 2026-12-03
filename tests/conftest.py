"""Shared fixtures for preference, filter, and LLM tests."""

from __future__ import annotations

import pytest

from src.models.preferences import RestaurantCandidate, UserPreferences


def make_candidate(
    name: str,
    *,
    location: str = "Banashankari",
    city: str = "Banashankari",
    cuisines: tuple[str, ...] = ("South Indian",),
    rating: float | None = 4.2,
    votes: int = 100,
    cost_for_two: int | None = 300,
    rest_type: str = "Casual Dining",
    dish_liked: str = "Dosa",
    listed_in_type: str = "Delivery",
    online_order: bool = True,
    book_table: bool = False,
    address: str = "100 Main Road",
    url: str = "https://example.com/r",
) -> RestaurantCandidate:
    return RestaurantCandidate(
        name=name,
        location=location,
        city=city,
        cuisines=cuisines,
        rating=rating,
        votes=votes,
        cost_for_two=cost_for_two,
        rest_type=rest_type,
        dish_liked=dish_liked,
        listed_in_type=listed_in_type,
        online_order=online_order,
        book_table=book_table,
        address=address,
        url=url,
    )


@pytest.fixture
def sample_preferences() -> UserPreferences:
    return UserPreferences(
        location="Banashankari",
        budget="low",
        cuisine="South Indian",
        min_rating=4.0,
        additional_preferences="family friendly, quick service",
    )


@pytest.fixture
def sample_candidates() -> tuple[RestaurantCandidate, ...]:
    return (
        make_candidate("Spice Garden", rating=4.5, votes=220, cost_for_two=350),
        make_candidate(
            "Dosa House",
            rating=4.3,
            votes=180,
            cost_for_two=250,
            rest_type="Quick Bites",
            dish_liked="Masala Dosa",
        ),
        make_candidate(
            "Cafe Corner",
            cuisines=("Cafe", "Continental"),
            rating=4.1,
            votes=90,
            cost_for_two=400,
            rest_type="Cafe",
            dish_liked="Pasta",
        ),
    )
