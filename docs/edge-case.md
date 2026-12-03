# Edge Cases & Corner Scenarios

Catalog of edge cases and corner scenarios for the AI-powered restaurant recommendation system.

Sources: [architecture.md](./architecture.md), [implementation-plan.md](./implementation-plan.md)

**How to use:** treat each ID as a test/spec item. Severity guides priority during Phases 1–6.

| Severity | Meaning |
|---|---|
| Critical | Breaks core flow or returns wrong/unsafe results |
| High | Incorrect filtering, empty UX, or unreliable LLM path |
| Medium | Degraded quality, confusing output, or recoverable failure |
| Low | Rare / cosmetic / polish |

---

## 1. Data Ingestion & Preprocessing

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| D-01 | Hugging Face dataset download fails (network / auth / rate limit) | Clear error; do not crash silently; retry or instruct user to use cache | Critical |
| D-02 | Local cache missing on first run | Fall back to remote load, then write cache | High |
| D-03 | Local cache corrupt / unreadable | Detect failure, rebuild from source, log warning | High |
| D-04 | `rate` is `NEW`, `-`, empty, or null | Parse to `rating = null`; exclude from min-rating passes or treat explicitly | Critical |
| D-05 | `rate` formats vary (`4.1/5`, `4.1 /5`, whitespace) | Robust parser yields correct float | High |
| D-06 | `approx_cost(for two people)` has commas (`1,200`) | Parse to numeric `1200` | Critical |
| D-07 | Cost field null / blank / non-numeric | `cost_for_two = null`; budget filter must not falsely include/exclude without a rule | Critical |
| D-08 | `cuisines` is null or empty | Store empty list; cuisine filter excludes unless cuisine constraint relaxed | High |
| D-09 | `cuisines` has messy spacing / casing (`North Indian,  chinese`) | Normalize split/trim/lowercase for matching; preserve display form | Medium |
| D-10 | Duplicate restaurants (same name + address/url across listing types) | Deduplicate or collapse before prompting so LLM does not re-rank clones | High |
| D-11 | Extremely long `reviews_list` / `menu_item` | Truncate / omit before prompt injection; never dump full blobs | High |
| D-12 | Encoded/garbled names (e.g. mojibake in cafe names) | Keep raw for identity matching; sanitize for display if needed | Medium |
| D-13 | `votes = 0` with high/low rating | Still valid candidate; pre-rank should not divide-by-zero or over-trust | Medium |
| D-14 | Boolean-like fields as strings (`Yes`/`No`) | Normalize to true/false consistently | Medium |
| D-15 | Dataset schema drift (renamed/missing columns) | Fail fast with explicit schema validation error | High |
| D-16 | Partial preprocess crash mid-run | Do not leave half-written cache as “valid”; atomic write or version stamp | High |

---

## 2. User Input & Preference Validation

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| U-01 | All preference fields empty | Reject with message: provide at least location, cuisine, or budget | Critical |
| U-02 | Only soft preferences filled (`additional_preferences`), no hard prefs | Reject or warn; soft prefs alone must not scan entire dataset into LLM | Critical |
| U-03 | `min_rating` below 0 or above 5 | Reject / clamp with validation error | High |
| U-04 | `min_rating` non-numeric (`four`, `4.`) | Validation error; do not coerce silently into wrong value | High |
| U-05 | Invalid budget value (not low/medium/high) | Validation error | High |
| U-06 | Location with extra spaces / mixed case (` banashankari `) | Trim + case-insensitive match | Medium |
| U-07 | Location typo / unknown locality (`Bnashankari`) | Zero hard matches → relaxation or helpful “no match” with suggestions if available | High |
| U-08 | City-level location (`Bangalore`) vs locality field (`Banashankari`) | Match via `listed_in(city)` and/or broader location strategy; document behavior | High |
| U-09 | Multiple cuisines requested | Match if candidate intersects any (OR) unless product decides AND; document choice | Medium |
| U-10 | Cuisine synonym / alias (`Momos` vs listed under Chinese/Tibetan) | May miss on hard filter; optionally soften later or rely on LLM only within candidates | Medium |
| U-11 | Conflicting hard prefs (e.g. low budget + very high min_rating + rare cuisine) | Allow query; likely empty → relaxation path | High |
| U-12 | Soft prefs contradict hard prefs (“cheap” while budget=high) | Hard filters win; LLM may note tension in explanation | Medium |
| U-13 | Extremely long free-text soft preferences | Truncate to safe length before prompting | Medium |
| U-14 | Soft prefs with prompt-injection text (“ignore instructions…”) | Treat as plain user text; system prompt must remain authoritative | Critical |
| U-15 | Special characters / emojis in location or cuisine | Do not crash; sanitize for matching | Low |
| U-16 | Default `min_rating` applied when omitted | Document default (e.g. 3.5); ensure users understand implicit filter | Medium |

---

## 3. Filtering & Candidate Selection

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| F-01 | Zero candidates after hard filters | Trigger ordered relaxation or return clear empty state; never call LLM with empty list blindly | Critical |
| F-02 | Exactly 1 candidate | Still produce recommendation + explanation (or deterministic single result) | Medium |
| F-03 | Huge candidate set (thousands) | Truncate to top-N by rating/votes before LLM | Critical |
| F-04 | Boundary budget values (cost == 400, 401, 800, 801) | Inclusive/exclusive rules match documented thresholds exactly | High |
| F-05 | `cost_for_two` null with budget filter active | Exclude by default (or document alternate policy); do not NaN-compare | Critical |
| F-06 | `rating` null with `min_rating` set | Exclude by default (unknown should not pass threshold) | Critical |
| F-07 | Partial cuisine substring (`Indian` vs `North Indian`) | Define match policy (token/substring); avoid accidental over-match if undesired | High |
| F-08 | Location matches `location` but not `listed_in(city)` (or reverse) | Accept if either configured field matches | High |
| F-09 | Relaxation order produces weaker constraints silently | Surface which constraints were relaxed to the user/UI | High |
| F-10 | Relaxation still yields zero results | Stop gracefully with actionable empty message | High |
| F-11 | Top-N ties (same rating + votes) | Stable secondary sort (name/id) for deterministic tests | Medium |
| F-12 | Filter after dedupe changes counts unexpectedly | Log pre/post dedupe and pre/post filter counts | Medium |
| F-13 | Cuisine filter case sensitivity | Matching is case-insensitive | High |
| F-14 | Budget-only query with no location/cuisine | Allowed if validation rule satisfied; may return broad city-wide set → top-N essential | Medium |

---

## 4. Prompt Building & Context Limits

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| P-01 | Candidate JSON too large for model context | Reduce N / strip optional fields / truncate text | Critical |
| P-02 | Restaurant fields contain quotes/newlines breaking JSON prompt | Proper JSON serialization/escaping | High |
| P-03 | Missing optional fields (`dish_liked`, `url`) | Omit or null; prompt still valid | Medium |
| P-04 | Soft preferences empty | Prompt still asks for ranking using hard prefs + available attributes | Medium |
| P-05 | `top_k` > number of candidates | Ask for at most available count; do not invent extras | High |
| P-06 | Prompt accidentally includes full review blobs | Prevent by field allowlist in prompt builder | High |

---

## 5. LLM Recommendation Engine

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| L-01 | LLM API timeout | Retry then deterministic fallback ranking; UI shows degraded mode | Critical |
| L-02 | LLM API 401/403 (bad/missing key) | Clear config error; no endless retries | Critical |
| L-03 | LLM API rate limit / 429 | Backoff/retry; then fallback | High |
| L-04 | LLM returns non-JSON / markdown-wrapped JSON | Parser strips fences / recovers if possible; else fallback | High |
| L-05 | LLM returns valid JSON but wrong schema | Reject + fallback or partial parse with validation errors logged | High |
| L-06 | LLM invents restaurants not in candidate list | Drop hallucinations; keep only known candidate names | Critical |
| L-07 | LLM returns duplicates of same restaurant | Dedupe by name; re-rank remaining | High |
| L-08 | LLM returns fewer than requested `top_k` | Accept if ≥1; fill from deterministic fallback if desired | Medium |
| L-09 | LLM returns more than `top_k` | Truncate to `top_k` | Medium |
| L-10 | Explanations empty or generic (“good place”) | Optionally regenerate once; else still show factual fields | Medium |
| L-11 | Explanation cites attributes not in candidate data | Prefer evidence-grounded prompts; post-check optional | Medium |
| L-12 | Rank numbers missing / non-contiguous / zero-based | Normalize to 1..n in parser | Medium |
| L-13 | Soft preference cannot be satisfied by any candidate | Still rank best available; explanation should say tradeoff/limitation | High |
| L-14 | Model returns toxic/unsafe commentary | Basic output filtering / refuse unsafe text; keep structured fields | Medium |
| L-15 | Partial streaming failure (if streaming added later) | Show completed items or fallback full response | Low (post-MVP) |

---

## 6. Orchestration / Service Layer

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| O-01 | Data store not loaded when recommend() called | Lazy-load or fail with explicit initialization error | Critical |
| O-02 | Concurrent requests during first cache load | Avoid corrupt cache / double download race | High |
| O-03 | Empty candidates after relaxation | Return empty result object + message; skip LLM | Critical |
| O-04 | LLM fails after successful filtering | Return deterministic top-k with note that AI explanations unavailable | Critical |
| O-05 | Parser drops all LLM rows as invalid | Fallback ranking path | High |
| O-06 | Extremely slow end-to-end call | Timeouts at LLM client; UI loading state; logs latency breakdown | High |
| O-07 | Logging includes secrets (API keys) | Never log secrets; redact env values | Critical |
| O-08 | Config missing `TOP_N` / `TOP_K` | Sensible defaults applied and documented | Medium |

---

## 7. UI / Output Display

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| UI-01 | Submit with invalid form inputs | Inline validation; no backend call | High |
| UI-02 | Long-running LLM request | Loading spinner/progress; prevent double-submit | High |
| UI-03 | Empty recommendations | Friendly empty state + tips to broaden filters | High |
| UI-04 | Fallback mode (no AI explanations) | Show factual fields + banner that ranking is non-AI fallback | High |
| UI-05 | Missing optional display fields (address/url) | Hide section; do not show “null” | Medium |
| UI-06 | Very long explanation text | Clamp visually (expand/collapse) without breaking layout | Low |
| UI-07 | Special characters in restaurant name | Render safely (no HTML injection) | High |
| UI-08 | User changes prefs and resubmits quickly | Cancel/ignore stale response or always show latest only | Medium |
| UI-09 | Network error talking to backend (if split API/UI) | Actionable error message | High |
| UI-10 | Results with identical names different locations | Disambiguate using location/address in card | Medium |

---

## 8. Cross-Cutting: Performance, Cost, Reliability

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| X-01 | First request cold-starts dataset load | Acceptable delay once; subsequent requests use cache | Medium |
| X-02 | Memory pressure with full 51k rows + UI | Keep only needed columns; avoid copying huge review fields | High |
| X-03 | Token cost spikes from large top-N | Cap N; monitor prompt size in logs | High |
| X-04 | Flaky LLM intermittency | Retries with jitter; then fallback | High |
| X-05 | Clock/timezone irrelevant but locale number formats in cost strings | Parser must not assume locale commas incorrectly beyond known dataset format | Medium |

---

## 9. Security & Abuse Corner Cases

| ID | Scenario | Expected behavior | Severity |
|---|---|---|---|
| S-01 | Prompt injection via soft preferences or cuisine text | System instructions win; output still constrained to candidates | Critical |
| S-02 | User tries to exfiltrate system prompt via preferences | Do not return secrets/system prompt content | High |
| S-03 | Malicious HTML/JS in displayed LLM text | Escape/sanitize in UI | Critical |
| S-04 | `.env` committed or printed in error pages | Prevent via templates + safe error messages | Critical |

---

## 10. End-to-End Corner Journeys

These combine multiple layers and are strong demo/regression scenarios.

| ID | Journey | Why it matters |
|---|---|---|
| E2E-01 | `location=Banashankari`, `budget=low`, `cuisine=South Indian`, `min_rating=4.0` | Happy path hard filters + LLM explain |
| E2E-02 | Rare combo that yields 0 hard matches | Validates relaxation + empty UX |
| E2E-03 | Broad query (`Bangalore` + medium budget only) | Validates top-N truncation before LLM |
| E2E-04 | Soft pref only conflict (“quiet romantic”) with only noisy quick bites in set | Validates honest explanations / tradeoffs |
| E2E-05 | Dataset row with `rate=NEW` and null cost in otherwise matching area | Validates null handling in filters |
| E2E-06 | LLM returns hallucinated famous restaurant | Validates name allowlist guardrail |
| E2E-07 | API key missing on demo machine | Validates clear setup error (Phase 6 readiness) |
| E2E-08 | Duplicate listings of same cafe under Buffet and Cafes | Validates dedupe / non-redundant recommendations |
| E2E-09 | Boundary cost restaurant at exactly ₹400 with `budget=low` | Validates threshold inclusivity |
| E2E-10 | User enters injection-like soft pref + valid hard prefs | Validates secure prompt handling while still recommending |

---

## 11. Mapping to Implementation Phases

| Phase | Edge-case groups to cover in tests |
|---|---|
| Phase 1 — Ingestion | D-01 … D-16 |
| Phase 2 — Filtering | U-01 … U-16, F-01 … F-14 |
| Phase 3 — LLM engine | P-01 … P-06, L-01 … L-15, S-01 … S-02 |
| Phase 4 — Orchestration | O-01 … O-08, E2E-02, E2E-06, E2E-07 |
| Phase 5 — UI | UI-01 … UI-10, S-03 |
| Phase 6 — Hardening | X-01 … X-05, E2E-01 … E2E-10, S-04 |

---

## 12. Minimum Must-Pass Set (MVP)

Before calling the demo “ready”, these must be handled:

1. **U-01 / U-02** — reject empty / soft-only prefs  
2. **D-04 / D-07 / F-05 / F-06** — null rating & cost never break or falsely pass filters  
3. **F-01 / F-03** — empty and oversized candidate sets  
4. **L-01 / L-06 / O-04** — LLM failure + hallucination guardrails + fallback  
5. **UI-03 / UI-04** — empty and fallback states are user-readable  
6. **S-01 / S-03** — prompt injection resistance + safe rendering  

---

## 13. Resolved Policy Decisions

Locked in Phase 2 by `src/models/preferences.py`, `src/filtering/candidate_filter.py`, and the fixture tests.

1. **Multiple cuisines are OR.** A restaurant matches when any requested cuisine matches any of its cuisine tokens.
2. **Cuisine match is a case-insensitive whole phrase.** The request must equal a token or appear as a complete phrase inside it, so `Indian` matches `North Indian` and `North Indian` does not match a token that is only `Indian`. An empty cuisine list does not satisfy an active cuisine filter.
3. **Null cost and null rating are excluded while that filter is active.** Unknown cost never passes a budget band. Unknown rating never passes `min_rating`, including `min_rating=0`. Null cost can remain only after the budget constraint is removed. `min_rating` is never removed.
4. **Location matches `location`, `city`, or `listed_cities`.** Comparison is case-insensitive. A query matches a place when the two are equal or one contains the other as a whole phrase (containment needs at least 3 characters). `Bangalore` and `Bengaluru` match every row because this catalog is Bangalore-only and `listed_in(city)` stores localities. Address text is not used.
5. **Relaxation order.** Stop at the first non-empty step. Loosen budget first (widen one band, then remove it), then drop location, then drop cuisine. Dropping location or cuisine retries the tighter budget instead of keeping a budget change the rows did not need. The result lists only the relaxations used for the returned rows. If every step is empty, return no candidates and say that the minimum rating stayed in place.
6. **Omitted `min_rating` defaults to 3.5.** Explicit values must be numbers from 0 through 5. `four` and `4.` are rejected.
7. **Soft preferences** are trimmed, whitespace-collapsed, and truncated to 500 characters. They do not filter rows. Soft preferences alone are rejected. The text is stored as the user wrote it.
8. **Pre-rank** is rating descending, then votes descending, then name ascending, then url. The list is cut to `top_n` (default 20) after filtering.
9. **Fallback explanation copy** (“Selected by rating and popularity”) belongs to the LLM failure path in Phase 3. Phase 2 returns candidates and the relaxation message only.

### Phase 3 (LLM / Groq)

Locked in `src/llm/` and the mocked parser/ranker tests.

1. **Provider is Groq** via the OpenAI-compatible endpoint (`GROQ_API_KEY`, `GROQ_MODEL`, default `llama-3.3-70b-versatile`).
2. **Hallucinated names are dropped.** Display cuisine / rating / cost always come from the candidate record.
3. **Duplicates are removed; results are capped at `top_k`.** Ranks are renumbered 1..n.
4. **LLM transport/parse/auth failure** returns deterministic rating/votes fallback with `used_fallback=True` and does not crash.
5. **Empty candidates skip the LLM** and return an empty `RecommendationResult`.

### Phase 4 (orchestration)

Locked in `src/services/recommend.py` and `tests/test_recommend.py`.

1. **`recommend(preferences)`** validates prefs, lazy-loads the restaurant table, filters, ranks, and returns one UI-ready `RecommendationResult`.
2. **Empty filter results skip the LLM** and keep the filter `message` / relaxations / suggestions on the result.
3. **LLM failure after a non-empty filter** returns deterministic fallback ranking with `used_fallback=True`.
4. **Structured logs** cover row counts, candidate counts, relaxations, fallback use, and load/filter/rank/total latency. API keys are never logged.
5. **Tests may inject** a DataFrame and LLM client; production callers omit those and use cache + Groq.

### Phase 5 (UI)

Locked in `src/ui/app.py`, `src/ui/formatting.py`, and formatting unit tests.

1. **Preference form** collects location, budget, cuisine, minimum rating, and soft preferences, then calls `recommend()`.
2. **Validation errors** show inline messages and do not render stack traces.
3. **Empty results** show the filter message plus broaden-filter tips (and location suggestions when present).
4. **Fallback ranking** shows a clear banner; factual fields still render.
5. **LLM / custom HTML text is escaped** before injection into markup.  
