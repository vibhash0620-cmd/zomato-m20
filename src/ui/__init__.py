"""Presentation layer (Phase 5)."""

from src.ui.catalog import cuisine_options, location_options
from src.ui.formatting import (
    build_preference_payload,
    clamp_explanation,
    format_cost,
    format_cuisine,
    format_rating,
)

__all__ = [
    "build_preference_payload",
    "clamp_explanation",
    "cuisine_options",
    "format_cost",
    "format_cuisine",
    "format_rating",
    "location_options",
]
