"""Load the Zomato dataset and persist a processed local cache."""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

import pandas as pd

from src.ingestion.preprocess import (
    IngestionError,
    preprocess,
    validate_processed_schema,
)

logger = logging.getLogger(__name__)

DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"
CACHE_VERSION = 1
DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "restaurants.parquet"

_MEMORY: dict[str, pd.DataFrame] = {}


def clear_memory_cache() -> None:
    _MEMORY.clear()


def _meta_path(cache_path: Path) -> Path:
    return cache_path.with_suffix(".meta.json")


def load_raw_frame(*, retries: int = 2) -> pd.DataFrame:
    """Download the Hugging Face train split. Raises IngestionError with a usable message."""
    last_error: Exception | None = None
    attempts = max(1, retries + 1)
    for attempt in range(1, attempts + 1):
        try:
            from datasets import load_dataset

            dataset = load_dataset(DATASET_ID, split="train")
            return dataset.to_pandas()
        except Exception as exc:  # noqa: BLE001 — surface a single actionable error
            last_error = exc
            logger.warning(
                "Hugging Face download failed (attempt %s/%s): %s",
                attempt,
                attempts,
                exc,
            )
            if attempt < attempts:
                time.sleep(min(attempt, 3))
    raise IngestionError(
        "Failed to download the Zomato dataset from Hugging Face "
        f"({DATASET_ID}). Check your network connection and retry. "
        "If data/restaurants.parquet already exists, the next load will use that cache."
    ) from last_error


def write_cache_atomic(
    frame: pd.DataFrame,
    cache_path: Path,
    meta: dict[str, object] | None = None,
) -> None:
    """Write parquet via a temp file so a crash cannot leave a half-written cache."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = cache_path.with_name(cache_path.name + ".tmp")
    try:
        frame.to_parquet(temporary, index=False)
        os.replace(temporary, cache_path)
        if meta is not None:
            meta_path = _meta_path(cache_path)
            meta_temporary = meta_path.with_name(meta_path.name + ".tmp")
            meta_temporary.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            os.replace(meta_temporary, meta_path)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise


def read_cache(cache_path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(cache_path)
    validate_processed_schema(frame)
    return frame


def load_restaurants(
    cache_path: Path | None = None,
    *,
    refresh: bool = False,
    retries: int = 2,
) -> pd.DataFrame:
    """Return the processed restaurant table, building the cache on first use."""
    path = Path(cache_path) if cache_path is not None else DEFAULT_CACHE_PATH
    key = str(path.resolve())
    if not refresh and key in _MEMORY:
        return _MEMORY[key].copy()

    if path.exists() and not refresh:
        try:
            frame = read_cache(path)
        except Exception as exc:  # noqa: BLE001 — corrupt cache falls back to a rebuild
            logger.warning(
                "Processed cache at %s is unreadable (%s). Rebuilding from Hugging Face.",
                path,
                exc,
            )
            frame = _build_and_cache(path, retries=retries)
        else:
            _MEMORY[key] = frame
            return frame.copy()
    else:
        frame = _build_and_cache(path, retries=retries)

    _MEMORY[key] = frame
    return frame.copy()


def _build_and_cache(cache_path: Path, *, retries: int) -> pd.DataFrame:
    raw = load_raw_frame(retries=retries)
    processed = preprocess(raw)
    meta = {
        "dataset": DATASET_ID,
        "cache_version": CACHE_VERSION,
        "rows_in": int(processed.attrs.get("rows_in", len(raw))),
        "rows_out": int(processed.attrs.get("rows_out", len(processed))),
    }
    write_cache_atomic(processed, cache_path, meta)
    logger.info(
        "Cached %s processed restaurants (%s source rows) at %s",
        meta["rows_out"],
        meta["rows_in"],
        cache_path,
    )
    return processed
