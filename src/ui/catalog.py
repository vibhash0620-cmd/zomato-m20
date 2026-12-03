"""Catalog options for UI dropdowns (locations / cuisines)."""

from __future__ import annotations

from typing import Iterable

import pandas as pd

from src.ingestion.load_dataset import load_restaurants

ANY_LOCATION = ""
ANY_CUISINE = ""
CITY_WIDE_OPTIONS = ("Bangalore", "Bengaluru")


def _clean_labels(values: Iterable[object]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value is None:
            continue
        text = " ".join(str(value).split()).strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    cleaned.sort(key=lambda item: item.casefold())
    return cleaned


def location_options(frame: pd.DataFrame | None = None) -> tuple[str, ...]:
    """Return selectable locations: Any, city-wide options, then localities."""
    data = frame if frame is not None else load_restaurants()
    localities = _clean_labels(data["location"].tolist() if "location" in data.columns else [])
    result: list[str] = [ANY_LOCATION]
    seen = {ANY_LOCATION.casefold()}
    for item in [*CITY_WIDE_OPTIONS, *localities]:
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return tuple(result)


def cuisine_options(frame: pd.DataFrame | None = None) -> tuple[str, ...]:
    """Return selectable cuisines with an empty Any option first."""
    data = frame if frame is not None else load_restaurants()
    values: list[object] = []
    if "cuisines_display" in data.columns:
        for raw in data["cuisines_display"].tolist():
            if raw is None:
                continue
            text = str(raw).strip()
            if not text:
                continue
            values.extend(part.strip() for part in text.split(","))
    elif "cuisines" in data.columns:
        for raw in data["cuisines"].tolist():
            if isinstance(raw, (list, tuple)):
                values.extend(raw)
            elif raw is not None:
                values.append(raw)
    return (ANY_CUISINE, *_clean_labels(values))


def default_location_index(options: tuple[str, ...], preferred: str = "") -> int:
    """Return the index for the preferred location; defaults to Any (empty)."""
    preferred_key = preferred.casefold()
    for index, item in enumerate(options):
        if item.casefold() == preferred_key:
            return index
    return 0
