"""CORS origin parsing used by the FastAPI deploy path."""

from __future__ import annotations

import pytest

from src.config import DEFAULT_CORS_ORIGINS, parse_cors_origins


def test_parse_cors_origins_defaults_when_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert parse_cors_origins() == DEFAULT_CORS_ORIGINS
    assert parse_cors_origins("") == DEFAULT_CORS_ORIGINS
    assert parse_cors_origins("   ,  ") == DEFAULT_CORS_ORIGINS


def test_parse_cors_origins_merges_vercel_and_keeps_localhost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    origins = parse_cors_origins(
        "https://bitemind.vercel.app/, https://bitemind-git-main.vercel.app"
    )
    assert origins[0] == "http://localhost:3000"
    assert "http://127.0.0.1:3000" in origins
    assert "https://bitemind.vercel.app" in origins
    assert "https://bitemind-git-main.vercel.app" in origins
    assert all(not origin.endswith("/") for origin in origins)


def test_parse_cors_origins_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://demo.vercel.app")
    origins = parse_cors_origins()
    assert "https://demo.vercel.app" in origins
    assert "http://localhost:3000" in origins
