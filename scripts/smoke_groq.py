"""One-off live check that Groq credentials and chat completions work."""

from __future__ import annotations

from src.config import get_settings
from src.llm.client import GroqClient, LLMError


def main() -> int:
    settings = get_settings()
    print(f"key_set={bool(settings.groq_api_key)}")
    print(f"key_len={len(settings.groq_api_key)}")
    print(f"base_url={settings.groq_base_url}")
    print(f"model={settings.groq_model}")
    if not settings.groq_api_key:
        print("status=FAIL")
        print(
            "error=No API key found. Set GROQ_API_KEY (or LLM_API_KEY) in .env"
        )
        return 1

    try:
        client = GroqClient()
        text = client.complete(
            [
                {"role": "system", "content": "Reply with valid JSON only."},
                {
                    "role": "user",
                    "content": 'Return {"ok": true, "provider": "groq"} exactly.',
                },
            ],
            temperature=0,
        )
    except LLMError as exc:
        print("status=FAIL")
        print(f"error={type(exc).__name__}: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001
        print("status=FAIL")
        print(f"error={type(exc).__name__}: {exc}")
        return 1

    print("status=OK")
    print(f"response={text[:300]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
