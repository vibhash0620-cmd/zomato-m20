"""Diagnose Groq env loading without printing the full API key."""

from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values, load_dotenv

from src.config import get_settings


def main() -> int:
    env_path = Path(".env")
    print(f"cwd={Path.cwd()}")
    print(f"env_exists={env_path.exists()}")
    values = dotenv_values(env_path)
    print(f"keys={sorted(values)}")
    raw = values.get("GROQ_API_KEY")
    text = "" if raw is None else str(raw)
    stripped = text.strip()
    print(f"groq_key_present={raw is not None}")
    print(f"groq_key_nonempty={bool(stripped)}")
    print(f"groq_key_len={len(stripped)}")
    if stripped:
        print(f"groq_key_prefix={stripped[:4]!r}")
        quoted = stripped[0] in "\"'" or stripped[-1] in "\"'"
        print(f"groq_key_has_quotes={quoted}")
        print(f"groq_key_has_whitespace={any(ch.isspace() for ch in stripped)}")

    for name in (
        "GROQ_API_KEY",
        "LLM_API_KEY",
        "GROQ_MODEL",
        "LLM_MODEL",
        "GROQ_BASE_URL",
        "LLM_BASE_URL",
    ):
        value = (values.get(name) or "").strip()
        prefix = repr(value[:4]) if value else "None"
        print(f"{name}: set={bool(value)} len={len(value)} prefix={prefix}")

    load_dotenv(env_path, override=True)
    settings = get_settings()
    print(f"settings_key_set={bool(settings.groq_api_key)}")
    print(f"settings_model={settings.groq_model}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
