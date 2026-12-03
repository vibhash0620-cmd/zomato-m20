# Implementation Plan — AI-Powered Restaurant Recommendation System

Phase-wise plan for building the project described in [problemStatement.md](./problemStatement.md) and [architecture.md](./architecture.md).

## Guiding Principles

- Ship a working vertical slice early: filter candidates → LLM rank/explain → display results
- Enforce hard preferences with deterministic filters; use the LLM only for ranking and explanation
- Keep modules small and testable (`ingestion`, `filtering`, `llm`, `services`, `ui`)
- Prefer structured JSON LLM output so the UI can render reliably

## Recommended Default Stack

| Area | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Strong data + LLM ecosystem |
| Dataset | `datasets` (Hugging Face) | Direct load of source data |
| Data handling | pandas | Fast filtering / preprocessing |
| LLM access | Groq (OpenAI-compatible chat API) | Fast rank + explain calls |
| UI | Streamlit (MVP) or FastAPI + simple frontend | Fast preference form + results view |
| Config | `.env` + settings module | API keys and tunables outside code |
| Tests | pytest | Unit-test filters, parsers, preprocessing |

Stack can change; phase boundaries should stay the same.

---

## Phase 0 — Project Bootstrap

**Goal:** create a runnable repo skeleton with docs, config, and dependency management.

### Tasks

1. Initialize project structure per architecture module layout
2. Add dependency management (`requirements.txt` or `pyproject.toml`)
3. Add `.env.example` for LLM API key and tunables (`TOP_N`, `TOP_K`, budget thresholds)
4. Add basic README with setup / run instructions
5. Keep existing docs under `docs/` as source of truth

### Deliverables

- Project folders: `src/`, `tests/`, `data/`, `docs/`
- Installable dependencies
- Config template for secrets and knobs

### Exit criteria

- `pip install -r requirements.txt` (or equivalent) succeeds
- App entrypoint placeholder runs without crashing

---

## Phase 1 — Data Ingestion & Preprocessing

**Goal:** load the Zomato Hugging Face dataset and produce a clean, query-ready restaurant table.

**Dataset:** [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation)

### Tasks

1. Load the `train` split (~51.7k rows)
2. Keep only fields needed for filtering, prompting, and display
3. Implement preprocessing:
   - Parse `rate` → numeric `rating` (handle `NEW`, `-`, null)
   - Parse `approx_cost(for two people)` → numeric `cost_for_two`
   - Split/normalize `cuisines` into lists
   - Normalize booleans for `online_order` / `book_table`
   - Optionally deduplicate by name + address/url
4. Cache processed data locally (e.g. parquet/csv/pickle under `data/`)
5. Add a small data quality summary script (row counts, null rates, cost/rating distributions)

### Deliverables

- `src/ingestion/load_dataset.*`
- `src/ingestion/preprocess.*`
- Cached processed dataset
- Unit tests for parsers (rating, cost, cuisines)

### Exit criteria

- Processed dataset loads in under a few seconds from cache
- Key columns (`name`, `location`, `cuisines`, `rating`, `cost_for_two`) are usable for filtering
- Parser tests pass on representative edge cases

---

## Phase 2 — Preferences & Candidate Filtering

**Goal:** accept user preferences and deterministically produce a bounded candidate set.

### Tasks

1. Define `UserPreferences` and `RestaurantCandidate` models/dataclasses
2. Implement preference validation:
   - require at least one of location / cuisine / budget
   - validate `min_rating` range
   - normalize free-text soft preferences
3. Implement hard filters:
   - location vs `location` / `listed_in(city)`
   - cuisine intersection
   - budget band using cost thresholds
   - minimum rating
4. Pre-rank and truncate to top-N by `rating` + `votes`
5. Implement empty-result fallback/relaxation policy (document order of relaxation)
6. Add fixture-based filter tests

### Filter policy

Hard filters require a known rating at or above `min_rating` (default 3.5) and, when set, a known cost inside the budget band. `Indian` matches `North Indian`; several cuisines are OR. `Bangalore` and `Bengaluru` match the whole catalog. Address text is not a location.

If that query is empty, try a looser one and stop at the first hit. Budget gives way first, then location, then cuisine. A later change does not keep an earlier one when the tighter value still works, so a misspelled locality can drop location and keep the original budget. Minimum rating is never relaxed. The filter result names every relaxation that was actually used. Details live in `src/filtering/candidate_filter.py` and [edge-case.md](./edge-case.md).

### Suggested budget thresholds (tunable)

| Budget | Cost for two |
|---|---|
| low | ≤ 400 |
| medium | 401–800 |
| high | > 800 |

### Deliverables

- `src/models/preferences.*`
- `src/filtering/candidate_filter.*`
- Filter unit tests + sample query notebook/script

### Exit criteria

- Given known preferences, filter returns expected restaurants from a fixture slice
- Empty and oversized result cases behave predictably
- Candidate payload is compact enough for LLM prompting

---

## Phase 3 — Prompting & Recommendation Engine

**Goal:** turn candidates + preferences into ranked recommendations with explanations via an LLM.

### Tasks

1. Build prompt templates:
   - system instructions (use only provided candidates; no invented restaurants)
   - user payload (preferences + candidate JSON)
   - required output schema (ranked list + explanations + optional summary)
2. Implement LLM client wrapper (API key, model name, timeout, retries)
3. Implement response parser + schema validation
4. Guardrails:
   - drop recommendations whose names are not in the candidate set
   - enforce `top_k` limit
   - fallback ranking by rating/votes if LLM fails
5. Add prompt/parser tests with mocked LLM responses

### Deliverables

- `src/llm/prompt_builder.*`
- `src/llm/client.*`
- `src/llm/response_parser.*`
- Example prompt + sample parsed output in docs or tests

### Exit criteria

- Mocked end-to-end LLM path returns valid `RecommendationResult`
- Invalid/hallucinated restaurant names are rejected
- Failure path returns deterministic fallback without crashing

---

## Phase 4 — Orchestration Service

**Goal:** wire ingestion, filtering, and LLM ranking into one recommend use-case.

### Tasks

1. Implement `recommend(preferences) -> RecommendationResult` service
2. Ensure single flow:
   validate prefs → load data → filter → prompt → LLM → parse → return
3. Add structured logging (candidate counts before/after filter, latency, fallback used)
4. Expose simple programmatic API used by UI/CLI
5. Add integration test with mocked LLM + small local dataset slice

### Deliverables

- `src/services/recommend.*`
- Integration test covering happy path + empty candidates + LLM failure

### Exit criteria

- One function/API call produces UI-ready recommendations
- Logs make debugging empty/poor results straightforward
- Service remains UI-agnostic

---

## Phase 5 — User Interface & Output Display

**Goal:** let a user enter preferences and view ranked restaurants with explanations.

### Tasks

1. Build preference form:
   - location
   - budget (low/medium/high)
   - cuisine
   - minimum rating
   - additional preferences (free text)
2. Call orchestration service on submit
3. Render results cards/table with:
   - restaurant name
   - cuisine
   - rating
   - estimated cost
   - AI explanation
4. Show optional summary and helpful empty states
5. Add loading/error states for LLM latency and failures

### Deliverables

- `src/ui/` (or `app.py` for Streamlit) working local demo
- Basic UX polish for empty/error/loading cases

### Exit criteria

- User can complete a full preference → recommendation flow locally
- Each result shows the five required output fields from the problem statement
- Failures surface actionable messages (not stack traces)

---

## Phase 6 — Hardening, Evaluation & Release Readiness

**Goal:** make the MVP reliable, measurable, and easy to run for demos.

### Tasks

1. Expand unit/integration tests to critical paths
2. Tune:
   - budget thresholds
   - `TOP_N` candidates sent to LLM
   - `TOP_K` recommendations shown
   - prompt wording for sharper explanations
3. Add a small manual evaluation set (10–20 preference queries) and record quality notes
4. Improve README: setup, env vars, demo script, architecture links
5. Confirm out-of-scope boundaries (no orders/payments/delivery)

### Deliverables

- Test suite green for core modules
- Demo script / runbook
- Short evaluation notes (what works / known gaps)

### Exit criteria

- Fresh machine setup → first successful recommendation in one pass following README
- Core filters and parser tests pass
- Demo path is stable enough for walkthrough

---

## Optional Phase 7 — Enhancements (Post-MVP)

Only after Phases 0–6 are solid:

1. Semantic retrieval (embeddings) before LLM ranking
2. Multi-turn preference refinement chat
3. FastAPI backend + richer web UI
4. Streaming LLM responses in the UI
5. Map-based location picker
6. Offline/local LLM support

---

## Suggested Build Order (Summary)

```text
Phase 0  Bootstrap
   ↓
Phase 1  Dataset load + preprocess + cache
   ↓
Phase 2  Preferences + hard filtering + top-N
   ↓
Phase 3  Prompting + LLM rank/explain + parse/guardrails
   ↓
Phase 4  Orchestration service
   ↓
Phase 5  UI form + results display
   ↓
Phase 6  Tests, tuning, demo hardening
   ↓
Phase 7  Optional enhancements
```

## Definition of Done (Project MVP)

The project is done for MVP when all of the following are true:

1. Zomato dataset is ingested and preprocessed from Hugging Face
2. User can provide location, budget, cuisine, rating, and soft preferences
3. Hard filters produce a relevant candidate set
4. LLM returns ranked restaurants with explanations
5. UI displays name, cuisine, rating, cost, and explanation
6. Empty results and LLM failures are handled gracefully
7. README enables another person to run the demo locally

## Tracking Checklist

- [x] Phase 0 — Bootstrap
- [x] Phase 1 — Data ingestion & preprocessing
- [x] Phase 2 — Preferences & filtering
- [x] Phase 3 — LLM recommendation engine (Groq)
- [x] Phase 4 — Orchestration service
- [x] Phase 5 — UI & output display
- [ ] Phase 6 — Hardening & demo readiness
- [ ] Phase 7 — Optional enhancements (if pursued)
