"""Smoke checks for the Phase 0 skeleton."""

from src.config import get_settings


def test_settings_defaults_load():
    settings = get_settings()
    assert settings.top_n > 0
    assert settings.top_k > 0
    assert settings.budget_low_max < settings.budget_medium_max
    assert settings.groq_model
    assert settings.groq_base_url.startswith("http")
    assert settings.llm_timeout_seconds > 0
    assert settings.llm_max_retries >= 0
    assert "http://localhost:3000" in settings.cors_origins
