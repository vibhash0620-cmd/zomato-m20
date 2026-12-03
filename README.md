# Zomato Restaurant Recommendation System

AI-powered restaurant recommendations: filter the Zomato dataset with user preferences, then use an LLM to rank matches and explain why each one fits.

## Docs

- [Problem statement](docs/problemStatement.md)
- [Architecture](docs/architecture.md)
- [Implementation plan](docs/implementation-plan.md)
- [Edge cases](docs/edge-case.md)

## Setup

Requires Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Set `GROQ_API_KEY` in `.env` before calling the LLM. Filtering and bootstrap run without a key.

Tunables in `.env`:

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | _(empty)_ | Groq API key from https://console.groq.com |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | OpenAI-compatible Groq endpoint |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Chat model used for rank + explain |
| `LLM_TIMEOUT_SECONDS` | 30 | Per-request timeout |
| `LLM_MAX_RETRIES` | 2 | Retries for timeout / 429 / 5xx |
| `TOP_N` | 20 | Candidates sent to the LLM |
| `TOP_K` | 5 | Recommendations shown |
| `BUDGET_LOW_MAX` | 400 | Cost for two at or below this is `low` |
| `BUDGET_MEDIUM_MAX` | 800 | Cost for two above low and at or below this is `medium` |
| `CORS_ORIGINS` | _(localhost defaults)_ | Extra browser origins for CORS (comma-separated); add your Vercel URL when deploying |

## Run

### Primary UI — Next.js + FastAPI

Two processes: FastAPI on port 8000, Next.js on port 3000. Set `GROQ_API_KEY` (or `LLM_API_KEY`) in `.env` first so ranking can call Groq.

```powershell
# Terminal 1 — API
.\.venv\Scripts\Activate.ps1
python -m src.api
```

```powershell
# Terminal 2 — web UI
cd web
copy .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The Next app calls `GET /catalog` and `POST /recommend` on the API (`NEXT_PUBLIC_API_BASE_URL`, default `http://127.0.0.1:8000`).

### Alternate UI — Streamlit

```powershell
python app.py
```

Or:

```powershell
streamlit run src/ui/app.py
```

Open the local URL Streamlit prints (usually http://localhost:8501).

Build the processed restaurant cache (downloads the Hugging Face dataset on first run) and print a quality summary:

```powershell
python -m src.ingestion.summarize
```

Later runs read `data/restaurants.parquet` and should finish in a few seconds.

Filter that cache with the Phase 2 sample queries (a strict Banashankari search, a city-wide Bangalore search, and a typo that relaxes location):

```powershell
python -m src.filtering.sample_query
```

Pass `--location`, `--budget`, `--cuisine`, and `--min-rating` to run one query instead. Hard filters use location, budget, and cuisine. `min_rating` defaults to 3.5. If nothing matches, budget is loosened first, then location, then cuisine. The minimum rating stays in place, and the script prints which constraints were relaxed.

Run the Phase 4 end-to-end recommend pipeline (filter + Groq rank/explain):

```powershell
python -m src.services
```

Optional flags: `--location`, `--budget`, `--cuisine`, `--min-rating`, `--soft`, `--top-n`, `--top-k`.

```powershell
pytest
```

## Layout

```text
app.py                 launches the Streamlit UI (alternate)
web/                   Next.js 15 primary UI (Taste Directives → recommendations)
src/config.py          settings from .env
src/ingestion/         Phase 1 — dataset load and preprocess
src/models/            preference and candidate types
src/filtering/         hard filters, relaxation, and top-N selection
src/llm/               Phase 3 — Groq prompt, client, parser, ranker
src/services/          Phase 4 — recommend() orchestration
src/api/               FastAPI: /health, /catalog, /recommend
src/ui/                Streamlit preference form and results
data/                  processed dataset cache
docs/                  project context
```

Phases 0–5 are in place: data, filtering, Groq ranking, orchestration, Streamlit UI, and the FastAPI + Next.js web UI. Phase 6 covers hardening and demo polish.
