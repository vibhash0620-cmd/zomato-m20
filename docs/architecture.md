# Architecture — AI-Powered Restaurant Recommendation System

## 1. Purpose

This document describes the system architecture for an AI-powered restaurant recommendation service inspired by Zomato. The system combines structured filtering over a real restaurant dataset with an LLM that ranks candidates and explains why each recommendation fits the user’s preferences.

Related context: [problemStatement.md](./problemStatement.md)

## 2. High-Level Architecture

The system is organized into five logical layers that form a single request pipeline:

```text
┌─────────────────────────────────────────────────────────────┐
│                     Presentation Layer                      │
│            (UI / CLI — collect prefs, show results)         │
└────────────────────────────┬────────────────────────────────┘
                             │ UserPreferences
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                     Integration Layer                       │
│         (validate prefs → filter → build LLM prompt)        │
└──────────────┬──────────────────────────────┬───────────────┘
               │                              │
               ▼                              ▼
┌──────────────────────────┐    ┌─────────────────────────────┐
│     Data Layer           │    │   Recommendation Engine     │
│  Ingestion + store       │    │   LLM rank + explain        │
│  (Hugging Face dataset)  │    │                             │
└──────────────────────────┘    └──────────────┬──────────────┘
                                               │ RankedResults
                                               ▼
                                    Presentation Layer
```

**Design principle:** hard constraints (location, budget, cuisine, minimum rating) are enforced by deterministic filtering. Soft preferences (family-friendly, quick service, ambience, etc.) are interpreted by the LLM during ranking and explanation.

## 3. Component Breakdown

### 3.1 Data Ingestion

**Responsibility:** load, clean, and normalize the Zomato restaurant dataset so downstream filtering and prompting can rely on consistent fields.

**Source:** [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation) (~51.7k rows)

**Pipeline:**

1. Load the Hugging Face `train` split
2. Select fields needed for filtering, ranking context, and display
3. Clean / normalize values (ratings, cost, missing data, duplicates)
4. Persist a processed in-memory or local cache for repeated queries

**Primary fields used by the system:**

| Dataset field | Role in system |
|---|---|
| `name` | Display + LLM context |
| `location` | Hard filter (area / locality) |
| `listed_in(city)` | Broader city / listing filter |
| `cuisines` | Cuisine hard filter + LLM context |
| `rate` | Minimum rating hard filter |
| `votes` | Ranking signal (popularity / confidence) |
| `approx_cost(for two people)` | Budget hard filter |
| `rest_type` | Soft preference signal (e.g. Quick Bites) |
| `online_order` | Soft preference / display |
| `book_table` | Soft preference / display |
| `dish_liked` | Soft preference + explanation evidence |
| `listed_in(type)` | Soft preference (Buffet, Cafes, etc.) |
| `address` | Display |
| `url` | Optional outbound link |
| `reviews_list` | Optional truncated snippets for LLM context |
| `menu_item` | Optional context; often empty / noisy |

**Preprocessing rules (recommended):**

- Parse `rate` from strings like `4.1/5` into a numeric `rating` (drop or flag `NEW` / `-` / null)
- Parse `approx_cost(for two people)` into a numeric `cost_for_two` (handle commas)
- Normalize cuisine lists (split on commas, trim, lowercase for matching)
- Deduplicate near-identical restaurant rows where useful (same name + address / url)
- Cap or truncate long `reviews_list` / `menu_item` text before prompt injection

### 3.2 User Input

**Responsibility:** collect and validate preference inputs that drive filtering and LLM ranking.

**Preference model:**

```text
UserPreferences
├── location: string                 # e.g. "Banashankari", "Bangalore"
├── budget: "low" | "medium" | "high"
├── cuisine: string | string[]       # e.g. "Italian", "Chinese"
├── min_rating: number               # e.g. 4.0
└── additional_preferences: string   # free text soft prefs
```

**Budget mapping (suggested defaults):**

| Budget | Approx. cost for two |
|---|---|
| low | ≤ 400 |
| medium | 401–800 |
| high | > 800 |

Exact thresholds can be tuned after exploring the cost distribution in the dataset.

**Validation:**

- Require at least one of: location, cuisine, or budget
- Ensure `min_rating` is in a valid range (e.g. 0–5)
- Trim and normalize free-text preferences before prompt use

### 3.3 Integration Layer

**Responsibility:** turn validated preferences into a bounded candidate set and a structured LLM prompt.

**Steps:**

1. Apply hard filters on the processed dataset
2. Optionally pre-rank candidates by `rating` and `votes` to keep the top-N (e.g. 15–30)
3. Serialize candidates into a compact JSON/table for the prompt
4. Assemble the system + user prompt for the recommendation engine
5. Parse the LLM response into a typed result object for the UI

**Hard filter logic:**

```text
candidates = restaurants where
  location matches preference (location or listed_in(city))
  AND cuisine intersects requested cuisine(s)
  AND cost_for_two falls in budget band
  AND rating >= min_rating
```

**Fallback behavior:**

- If zero matches: relax least-critical constraint first (budget band widen → nearby locations → drop cuisine exactness) and surface that relaxation to the user
- If too many matches: keep top-N by rating/votes before LLM ranking

### 3.4 Recommendation Engine

**Responsibility:** rank filtered candidates and produce human-readable explanations using an LLM.

**Inputs:**

- `UserPreferences`
- Compact candidate list (structured restaurant records)
- Prompt instructions for ranking + explanation format

**Outputs:**

```text
RecommendationResult
├── summary?: string
└── recommendations: [
      {
        rank: number
        name: string
        cuisine: string
        rating: number | string
        estimated_cost: number | string
        explanation: string
        source_fields?: { location, rest_type, dish_liked, url, ... }
      }
    ]
```

**LLM responsibilities:**

- Rank candidates against hard + soft preferences
- Explain *why* each pick fits (cite cuisine, cost, rating, rest type, liked dishes, etc.)
- Optionally produce a short overall summary of the shortlist

**Non-LLM responsibilities (stay outside the model):**

- Dataset loading and cleaning
- Hard constraint enforcement
- Final schema validation of model output
- UI rendering

**Prompt design guidelines:**

- Instruct the model to use only provided candidate data (no invented restaurants)
- Ask for a fixed output schema (JSON preferred) for reliable parsing
- Include soft preferences explicitly and tell the model how to weigh them
- Limit candidate count and field length to control token cost/latency

### 3.5 Output Display

**Responsibility:** present ranked recommendations clearly to the end user.

**Per recommendation, show at minimum:**

- Restaurant name
- Cuisine
- Rating
- Estimated cost
- AI-generated explanation

**Optional enrichments:**

- Location / address
- Restaurant type
- Online order / table booking flags
- Link to original Zomato URL
- Overall shortlist summary from the LLM

## 4. End-to-End Request Flow

```text
User submits preferences
        │
        ▼
Validate UserPreferences
        │
        ▼
Load processed restaurant store (from cache if available)
        │
        ▼
Apply hard filters → candidate set
        │
        ├─ empty? → relax constraints / return helpful empty state
        │
        ▼
Select top-N candidates for prompting
        │
        ▼
Build LLM prompt (prefs + candidates + output schema)
        │
        ▼
Call LLM → ranked recommendations + explanations
        │
        ▼
Validate / normalize model response
        │
        ▼
Render results in UI
```

## 5. Suggested Module Layout

Technology choices can vary; the logical module boundaries should stay stable:

```text
project/
├── docs/
│   ├── problemStatement.md
│   └── architecture.md
├── data/                      # optional local cache of processed data
├── src/
│   ├── ingestion/
│   │   ├── load_dataset.py|ts
│   │   └── preprocess.py|ts
│   ├── models/
│   │   └── preferences.py|ts  # UserPreferences, RecommendationResult
│   ├── filtering/
│   │   └── candidate_filter.py|ts
│   ├── llm/
│   │   ├── prompt_builder.py|ts
│   │   ├── client.py|ts
│   │   └── response_parser.py|ts
│   ├── services/
│   │   └── recommend.py|ts    # orchestration / use-case service
│   └── ui/ or app/            # Streamlit / FastAPI / web frontend
└── tests/
    ├── test_preprocess.*
    ├── test_filters.*
    └── test_prompt_parsing.*
```

## 6. Data Contracts

### 6.1 Inbound — UserPreferences

| Field | Type | Required | Notes |
|---|---|---|---|
| `location` | string | recommended | Locality or city text |
| `budget` | enum | recommended | `low` / `medium` / `high` |
| `cuisine` | string or list | recommended | Exact or partial match against `cuisines` |
| `min_rating` | number | optional | Default e.g. `3.5` |
| `additional_preferences` | string | optional | Soft preferences for LLM |

### 6.2 Internal — RestaurantCandidate

Normalized record passed into filtering and prompting:

| Field | Type | Notes |
|---|---|---|
| `name` | string | |
| `location` | string | |
| `city` | string | from `listed_in(city)` |
| `cuisines` | string[] | normalized list |
| `rating` | number \| null | parsed from `rate` |
| `votes` | number | |
| `cost_for_two` | number \| null | parsed from approx cost |
| `rest_type` | string | |
| `dish_liked` | string \| null | |
| `listed_in_type` | string | |
| `online_order` | boolean | |
| `book_table` | boolean | |
| `address` | string | |
| `url` | string | |

### 6.3 Outbound — RecommendationResult

| Field | Type | Notes |
|---|---|---|
| `rank` | number | 1-based |
| `name` | string | Must match a candidate |
| `cuisine` | string | Display string |
| `rating` | number \| string | |
| `estimated_cost` | number \| string | Cost for two |
| `explanation` | string | LLM-generated fit rationale |
| `summary` | string | Optional overall blurb |

## 7. Cross-Cutting Concerns

### 7.1 Performance

- Cache the processed dataset in memory or on disk after first load
- Bound LLM context with top-N candidates and truncated text fields
- Prefer structured JSON responses to reduce brittle post-processing

### 7.2 Reliability

- Treat LLM output as untrusted: validate schema and ensure recommended names exist in the candidate set
- Provide deterministic fallback ranking (rating + votes) if the LLM call fails
- Log filter counts (pre/post) to diagnose empty or overly broad queries

### 7.3 Cost & Latency

- Hard filtering first minimizes tokens sent to the LLM
- Keep explanations concise (e.g. 1–3 sentences each)
- Allow configuring `top_k` recommendations independently of candidate `top_n`

### 7.4 Privacy & Safety

- Do not send unnecessary PII; this dataset is restaurant catalog data
- Avoid dumping full raw `reviews_list` blobs into prompts when short evidence fields suffice

## 8. Out of Scope

Unless explicitly added later, the architecture does **not** include:

- Order placement / cart / checkout
- Payments
- Live delivery tracking
- Real-time Zomato API sync
- User accounts or personalized long-term history

## 9. Architecture Decisions Summary

| Decision | Choice | Rationale |
|---|---|---|
| Constraint handling | Deterministic filters for hard prefs | Accuracy, cost control, explainable empty results |
| Ranking + narrative | Groq LLM over filtered candidates | Personalized, human-like explanations |
| LLM provider | Groq OpenAI-compatible chat API | Low-latency JSON rank + explain |
| Data source | Hugging Face Zomato dataset | Real-world restaurant catalog without needing live API access |
| Prompt payload | Top-N compact candidates | Balances quality with token/latency limits |
| Output shape | Structured recommendations + explanations | UI-friendly and testable |

## 10. Future Extensions

- Embeddings / semantic search over cuisine, dishes, and reviews before LLM ranking
- Multi-turn preference refinement chat
- Map-based location selection
- Evaluation harness (precision of hard filters + judged explanation quality)
- Streaming UI for partial LLM responses
