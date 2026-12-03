"""Launch the Streamlit preference → recommendation UI."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    ui_path = Path(__file__).resolve().parent / "src" / "ui" / "app.py"
    try:
        from streamlit.web import cli as stcli
    except ImportError as exc:  # pragma: no cover - environment issue
        raise SystemExit(
            "Streamlit is not installed. Run: pip install -r requirements.txt"
        ) from exc

    sys.argv = [
        "streamlit",
        "run",
        str(ui_path),
        "--server.headless=true",
    ]
    raise SystemExit(stcli.main())


if __name__ == "__main__":
    main()
