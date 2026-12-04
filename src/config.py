"""Runtime settings loaded from the environment and optional .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# Groq exposes an OpenAI-compatible chat completions API.
DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# llama-3.3-70b-versatile was shut down for free/dev tiers (2026-08-16).
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

# Local Next.js defaults. Production Vercel origins should be added via CORS_ORIGINS.
DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _first_env(*names: str, default: str = "") -> str:
    for name in names:
        raw = os.getenv(name)
        if raw is not None and raw.strip():
            return raw.strip()
    return default


def parse_cors_origins(raw: str | None = None) -> tuple[str, ...]:
    """Parse a comma-separated CORS_ORIGINS value; empty/missing keeps local defaults."""
    value = os.getenv("CORS_ORIGINS", "") if raw is None else raw
    parts = [part.strip().rstrip("/") for part in value.split(",") if part.strip()]
    if not parts:
        return DEFAULT_CORS_ORIGINS

    # Keep local defaults so `npm run dev` still works against a remote API.
    merged: list[str] = []
    for origin in (*DEFAULT_CORS_ORIGINS, *parts):
        if origin not in merged:
            merged.append(origin)
    return tuple(merged)


@dataclass(frozen=True)
class Settings:
    groq_api_key: str
    groq_base_url: str
    groq_model: str
    llm_timeout_seconds: float
    llm_max_retries: int
    top_n: int
    top_k: int
    budget_low_max: int
    budget_medium_max: int
    cors_origins: tuple[str, ...]


def get_settings() -> Settings:
    """Return settings. Missing API key is allowed so bootstrap and filter scripts can start.

    Accepts ``GROQ_*`` names, with ``LLM_API_KEY`` / ``LLM_BASE_URL`` / ``LLM_MODEL``
    as fallbacks when those are set instead.
    """
    return Settings(
        groq_api_key=_first_env("GROQ_API_KEY", "LLM_API_KEY"),
        groq_base_url=_first_env(
            "GROQ_BASE_URL",
            "LLM_BASE_URL",
            default=DEFAULT_GROQ_BASE_URL,
        )
        or DEFAULT_GROQ_BASE_URL,
        groq_model=_first_env("GROQ_MODEL", "LLM_MODEL", default=DEFAULT_GROQ_MODEL)
        or DEFAULT_GROQ_MODEL,
        llm_timeout_seconds=_float_env("LLM_TIMEOUT_SECONDS", 30.0),
        llm_max_retries=_int_env("LLM_MAX_RETRIES", 2),
        top_n=_int_env("TOP_N", 20),
        top_k=_int_env("TOP_K", 5),
        budget_low_max=_int_env("BUDGET_LOW_MAX", 400),
        budget_medium_max=_int_env("BUDGET_MEDIUM_MAX", 800),
        cors_origins=parse_cors_origins(),
    )
