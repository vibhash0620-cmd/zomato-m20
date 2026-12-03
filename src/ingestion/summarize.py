"""Print a short data-quality summary of the processed restaurant table."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.ingestion.load_dataset import DEFAULT_CACHE_PATH, load_restaurants
from src.ingestion.preprocess import PROCESSED_COLUMNS


def _series_stats(series: pd.Series) -> dict[str, float | int | None]:
    numeric = pd.to_numeric(series, errors="coerce")
    valid = numeric.dropna()
    if valid.empty:
        return {"count": 0, "nulls": int(numeric.isna().sum()), "min": None, "p50": None, "mean": None, "max": None}
    return {
        "count": int(valid.shape[0]),
        "nulls": int(numeric.isna().sum()),
        "min": float(valid.min()),
        "p50": float(valid.median()),
        "mean": float(valid.mean()),
        "max": float(valid.max()),
    }


def _is_empty(item: object) -> bool:
    if item is None:
        return True
    if isinstance(item, str):
        return not item.strip()
    if isinstance(item, (list, tuple, set)):
        return len(item) == 0
    if hasattr(item, "__len__") and not isinstance(item, (str, bytes)):
        try:
            return len(item) == 0  # type: ignore[arg-type]
        except TypeError:
            pass
    try:
        missing = pd.isna(item)
    except (TypeError, ValueError):
        return False
    return isinstance(missing, bool) and missing


def quality_summary(frame: pd.DataFrame) -> dict[str, object]:
    null_rates: dict[str, float] = {}
    for column in PROCESSED_COLUMNS:
        if column not in frame.columns:
            continue
        values = frame[column]
        if len(frame) == 0:
            null_rates[column] = 0.0
        else:
            null_rates[column] = float(values.map(_is_empty).mean())

    return {
        "rows": int(len(frame)),
        "columns": list(frame.columns),
        "null_or_empty_rates": null_rates,
        "rating": _series_stats(frame["rating"]) if "rating" in frame.columns else {},
        "cost_for_two": _series_stats(frame["cost_for_two"]) if "cost_for_two" in frame.columns else {},
        "locations": int(frame["location"].nunique(dropna=True)) if "location" in frame.columns else 0,
        "votes_zero": int((frame["votes"].fillna(0) == 0).sum()) if "votes" in frame.columns else 0,
    }


def format_summary(summary: dict[str, object]) -> str:
    lines = [
        f"rows_in: {summary.get('rows_in', 'unknown')}",
        f"rows: {summary['rows']}",
        f"locations: {summary['locations']}",
        f"votes_zero: {summary['votes_zero']}",
        "rating: " + json.dumps(summary["rating"]),
        "cost_for_two: " + json.dumps(summary["cost_for_two"]),
        "null_or_empty_rates:",
    ]
    rates = summary["null_or_empty_rates"]
    if isinstance(rates, dict):
        for column, rate in rates.items():
            lines.append(f"  {column}: {rate:.3f}")
    return "\n".join(lines)


def main(cache_path: Path | None = None) -> dict[str, object]:
    path = cache_path or DEFAULT_CACHE_PATH
    frame = load_restaurants(path)
    summary = quality_summary(frame)
    meta_path = path.with_suffix(".meta.json")
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        summary["rows_in"] = meta.get("rows_in")
    print(format_summary(summary))
    return summary


if __name__ == "__main__":
    main()
