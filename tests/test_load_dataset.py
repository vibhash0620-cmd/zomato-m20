"""Cache load, rebuild, and atomic write behavior."""

import pandas as pd
import pytest

from src.ingestion.load_dataset import (
    clear_memory_cache,
    load_restaurants,
    write_cache_atomic,
)
from src.ingestion.preprocess import IngestionError, preprocess


def _source_frame():
    return pd.DataFrame(
        [
            {
                "url": "https://www.zomato.com/bangalore/example",
                "address": "1 Main Road",
                "name": "Example",
                "online_order": "Yes",
                "book_table": "No",
                "rate": "4.2/5",
                "votes": 12,
                "location": "Banashankari",
                "rest_type": "Cafe",
                "dish_liked": "Cake",
                "cuisines": "Cafe, Italian",
                "approx_cost(for two people)": "500",
                "reviews_list": "Good",
                "menu_item": "[]",
                "listed_in(type)": "Cafes",
                "listed_in(city)": "Banashankari",
            }
        ]
    )


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_memory_cache()
    yield
    clear_memory_cache()


def test_missing_cache_downloads_then_writes(tmp_path, monkeypatch):
    cache_path = tmp_path / "restaurants.parquet"
    monkeypatch.setattr(
        "src.ingestion.load_dataset.load_raw_frame",
        lambda retries=2: _source_frame(),
    )
    frame = load_restaurants(cache_path)
    assert cache_path.exists()
    assert (tmp_path / "restaurants.meta.json").exists()
    assert frame.iloc[0]["name"] == "Example"
    assert frame.iloc[0]["rating"] == pytest.approx(4.2)
    again = load_restaurants(cache_path)
    assert len(again) == 1


def test_corrupt_cache_rebuilds(tmp_path, monkeypatch, caplog):
    cache_path = tmp_path / "restaurants.parquet"
    cache_path.write_bytes(b"not parquet")
    monkeypatch.setattr(
        "src.ingestion.load_dataset.load_raw_frame",
        lambda retries=2: _source_frame(),
    )
    with caplog.at_level("WARNING"):
        frame = load_restaurants(cache_path)
    assert len(frame) == 1
    assert "unreadable" in caplog.text
    reloaded = pd.read_parquet(cache_path)
    assert reloaded.iloc[0]["location"] == "Banashankari"


def test_download_failure_raises_clear_error(tmp_path, monkeypatch):
    def _boom(retries=2):
        raise IngestionError(
            "Failed to download the Zomato dataset from Hugging Face. Check your network connection."
        )

    monkeypatch.setattr("src.ingestion.load_dataset.load_raw_frame", _boom)
    with pytest.raises(IngestionError, match="network"):
        load_restaurants(tmp_path / "missing.parquet")


def test_atomic_write_leaves_existing_cache_if_write_fails(tmp_path, monkeypatch):
    cache_path = tmp_path / "restaurants.parquet"
    original = preprocess(_source_frame())
    write_cache_atomic(original, cache_path, {"rows_out": 1})

    def _fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_parquet", _fail)
    with pytest.raises(OSError, match="disk full"):
        write_cache_atomic(original, cache_path, {"rows_out": 1})
    assert pd.read_parquet(cache_path).iloc[0]["name"] == "Example"
    assert not (tmp_path / "restaurants.parquet.tmp").exists()
