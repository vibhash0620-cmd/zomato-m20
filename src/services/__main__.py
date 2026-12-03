"""Allow ``python -m src.services`` to run the recommend CLI."""

from src.services.recommend import main

raise SystemExit(main())
