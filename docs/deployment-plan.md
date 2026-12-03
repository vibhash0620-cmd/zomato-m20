# Deployment Plan — Vercel (Frontend) + Railway (Backend)

Free / freemium deploy for BiteMind: **Next.js on Vercel**, **FastAPI on Railway**, **Groq** for LLM ranking.

Related docs: [architecture.md](./architecture.md), [implementation-plan.md](./implementation-plan.md).

---

## 1. Target architecture

```
Browser
   │
   ▼
Vercel  (web/ — Next.js 15)
   │  NEXT_PUBLIC_API_BASE_URL → https://<service>.up.railway.app
   ▼
Railway (repo root — FastAPI / uvicorn)
   │  GROQ_API_KEY, dataset cache under data/
   ▼
Groq API  (+ Hugging Face on first boot if parquet cache is missing)
```

| Layer | Service | What runs | Cost model |
|---|---|---|---|
| Frontend | [Vercel](https://vercel.com) | `web/` Next.js app | Hobby (free) |
| Backend | [Railway](https://railway.app) | `python -m uvicorn src.api.app:app` | Free trial / limited monthly credits |
| LLM | [Groq](https://console.groq.com) | Rank + explain | Free tier (rate limits apply) |
| Dataset | Hugging Face | First-time cache build if `data/restaurants.parquet` is absent | Free download |

Deploy **Railway first**, then **Vercel**, so the UI has a real API URL.

---

## 2. Prerequisites

- [ ] GitHub (or GitLab/Bitbucket) remote with this repo pushed
- [ ] [Vercel](https://vercel.com) account linked to that Git host
- [ ] [Railway](https://railway.app) account with enough free credits for a small always-on or low-traffic service
- [ ] [Groq](https://console.groq.com) API key
- [ ] Local sanity check: `python -m src.api` + `npm run dev` in `web/` works
- [ ] Optional but recommended: pre-build cache locally (`python -m src.ingestion.summarize`) so you understand cold-start time

---

## 3. Pre-deploy code changes (required)

Status: implemented in-repo (`src/api/__main__.py` host/`PORT`, `CORS_ORIGINS` via `src/config.py` + FastAPI middleware, `pyarrow` in `requirements.txt`, root `Procfile`). Still set Railway/Vercel env vars and add your real Vercel URL to `CORS_ORIGINS` at deploy time.

These gaps will break production if left as-is. Do them **before** connecting Vercel/Railway.

### 3.1 Bind FastAPI to `0.0.0.0` and Railway `PORT`

`src/api/__main__.py` currently listens on `127.0.0.1:8000`, which is unreachable outside the container.

**Preferred start command on Railway** (no need to change `__main__.py` if you set this in the dashboard):

```bash
uvicorn src.api.app:app --host 0.0.0.0 --port $PORT
```

If you keep `python -m src.api`, update `__main__.py` to use `host="0.0.0.0"` and `port=int(os.environ.get("PORT", "8000"))`.

### 3.2 Allow the Vercel origin in CORS

`src/api/app.py` only allows `localhost:3000`. Browser calls from `*.vercel.app` will be blocked.

Update `CORSMiddleware` to also allow:

- Production Vercel URL (e.g. `https://bitemind.vercel.app`)
- Optional: preview URLs via env, e.g. `CORS_ORIGINS` comma-separated list, or regex for `*.vercel.app`

Suggested approach:

```text
CORS_ORIGINS=http://localhost:3000,https://<your-app>.vercel.app
```

Parse that env var in `create_app()` and pass it to `allow_origins`. Redeploy Railway after changing the Vercel production domain.

### 3.3 Parquet engine dependency

Processed cache uses `DataFrame.to_parquet` / `read_parquet`. Ensure **`pyarrow`** (or `fastparquet`) is in `requirements.txt` so Railway installs it. Without it, first boot fails when building or reading `data/restaurants.parquet`.

### 3.4 Dataset cache strategy

`data/*` is gitignored (except `data/.gitkeep`). On Railway, first request that loads restaurants will:

1. Download [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation) (~51.7k rows)
2. Preprocess and write `data/restaurants.parquet` (~5 MB locally)

Implications:

- First cold start can take **several minutes** and needs outbound network + enough RAM/disk
- Ephemeral filesystem: **redeploys wipe the cache** unless you use a Railway volume mounted at `data/`
- Optional speed-up: commit a built `restaurants.parquet` (and adjust `.gitignore`) or add a Railway volume + one-time `python -m src.ingestion.summarize` release command

### 3.5 Do not deploy secrets

Never commit `.env` or `web/.env.local`. Set secrets only in Railway / Vercel dashboards.

---

## 4. Backend — Railway

### 4.1 Create the service

1. New Project → **Deploy from GitHub repo**
2. Select this repository
3. Root directory: **repository root** (not `web/`)
4. Railway should detect Python via `requirements.txt`

### 4.2 Build & start

| Setting | Value |
|---|---|
| Build | `pip install -r requirements.txt` (default) |
| Start | `uvicorn src.api.app:app --host 0.0.0.0 --port $PORT` |
| Watch paths (optional) | `src/**`, `requirements.txt`, `data/**` |

Optional `Procfile` at repo root (Railway also accepts dashboard start command):

```text
web: uvicorn src.api.app:app --host 0.0.0.0 --port $PORT
```

Optional `runtime.txt` if you need a pinned Python (e.g. `3.12`).

### 4.3 Environment variables (Railway)

| Variable | Required | Notes |
|---|---|---|
| `GROQ_API_KEY` | **Yes** | From Groq console |
| `GROQ_BASE_URL` | No | Default `https://api.groq.com/openai/v1` |
| `GROQ_MODEL` | No | Default `llama-3.3-70b-versatile` |
| `LLM_TIMEOUT_SECONDS` | No | Default `30` |
| `LLM_MAX_RETRIES` | No | Default `2` |
| `TOP_N` | No | Default `20` |
| `TOP_K` | No | Default `5` |
| `BUDGET_LOW_MAX` | No | Default `400` |
| `BUDGET_MEDIUM_MAX` | No | Default `800` |
| `CORS_ORIGINS` | **Yes** (after 3.2) | Include Vercel prod URL + localhost for local UI against prod API if needed |
| `PORT` | Set by Railway | Do not hardcode; uvicorn must read `$PORT` |

### 4.4 Networking

1. Generate a public HTTPS domain in Railway (**Settings → Networking → Generate Domain**)
2. Note the URL: `https://<name>.up.railway.app`
3. Smoke-test:
   - `GET https://<name>.up.railway.app/health` → `{"status":"ok"}` (or equivalent `HealthResponse`)
   - `GET https://<name>.up.railway.app/catalog` → locations + cuisines (may be slow on first call while cache builds)
   - `POST https://<name>.up.railway.app/recommend` with a small JSON body and valid Groq key

### 4.5 Optional hardening on Railway

- [ ] Attach a **volume** at `/app/data` (or project `data/`) so parquet survives redeploys
- [ ] Set a **health check** path: `/health`
- [ ] Cap memory if free credits are tight; watch first-build RAM during HF download + pandas
- [ ] Turn on sleep / scale-to-zero only if you accept cold starts (Hobby UX tradeoff)

---

## 5. Frontend — Vercel

### 5.1 Create the project

1. New Project → import the **same** Git repo
2. **Root Directory:** `web`
3. Framework preset: **Next.js** (auto)
4. Build settings (defaults are fine):

| Setting | Value |
|---|---|
| Install | `npm install` |
| Build | `npm run build` |
| Output | Next.js default (no static export required) |
| Node | 18+ (Vercel default) |

### 5.2 Environment variables (Vercel)

| Variable | Environment | Value |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Production (and Preview if desired) | `https://<name>.up.railway.app` **no trailing slash** |

`NEXT_PUBLIC_*` is inlined at **build** time. After changing it, **redeploy** the frontend.

Use Production + Preview:

- Production → Railway production URL
- Preview → same Railway URL, or a separate Railway staging service if you add one later

### 5.3 Deploy

1. Deploy Production
2. Open `https://<project>.vercel.app`
3. Confirm the form loads locations/cuisines from `/catalog`
4. Submit preferences and confirm `/recommend` returns ranked results

### 5.4 Local UI against production API (optional)

In `web/.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=https://<name>.up.railway.app
```

Ensure that Vercel origin (or `http://localhost:3000`) is listed in Railway `CORS_ORIGINS`.

---

## 6. Deployment order checklist

1. [ ] Land pre-deploy fixes (host/`PORT`, CORS env, `pyarrow`, optional volume/cache)
2. [ ] Push to GitHub
3. [ ] Create Railway service → set env vars → set start command → generate domain
4. [ ] Verify `/health`, `/catalog`, `/recommend` on Railway
5. [ ] Create Vercel project → root `web` → set `NEXT_PUBLIC_API_BASE_URL` → deploy
6. [ ] Add final Vercel URL to Railway `CORS_ORIGINS` → redeploy Railway
7. [ ] End-to-end test in the browser (idle → loading → results)
8. [ ] Confirm Groq usage / Railway credit burn after a few recommends

---

## 7. Verification matrix

| Check | Expected |
|---|---|
| Railway `/health` | 200 JSON |
| Railway `/catalog` | Non-empty `locations` and `cuisines` |
| Railway `/recommend` | Ranked list + explanations when Groq key is set |
| Vercel homepage | Preference form renders |
| Browser network tab | Calls go to Railway host, not `127.0.0.1:8000` |
| CORS | No browser CORS errors on `/catalog` or `/recommend` |
| Missing Groq key | Clear API/UI error, not a silent hang |
| Cold start | First catalog/recommend after idle/redeploy eventually succeeds |

---

## 8. Free-tier limits & operational notes

| Risk | Mitigation |
|---|---|
| Railway free credits run out | Monitor usage; sleep service when unused; keep parquet on a volume to avoid repeated HF builds |
| First boot downloads HF dataset | Prefer volume or committed parquet; warn users of first-load latency |
| Groq rate limits / quotas | Keep `TOP_N` modest; handle 429 via existing `LLM_MAX_RETRIES` |
| Vercel preview URLs change | Prefer env-driven `CORS_ORIGINS` or allow `*.vercel.app` carefully |
| `NEXT_PUBLIC_API_BASE_URL` stale | Redeploy Vercel after any Railway domain change |
| Monorepo confusion | Vercel root = `web`; Railway root = repo root |

Railway’s “free” offering is **credit-based**, not unlimited forever. For a student/demo app with light traffic it is usually enough; for always-on production traffic, budget for paid Railway or move the API later (e.g. Render free web service) while keeping Vercel.

---

## 9. Rollback

| Layer | Action |
|---|---|
| Vercel | Redeploy previous Deployment in the dashboard, or revert the Git commit and push |
| Railway | Redeploy previous successful deployment; keep prior env vars |
| Bad API URL in UI | Fix `NEXT_PUBLIC_API_BASE_URL` and redeploy Vercel |
| Bad CORS | Fix `CORS_ORIGINS` on Railway and redeploy API only |

---

## 10. Out of scope for this plan

- Custom domains / DNS
- CI beyond Vercel/Railway Git auto-deploy
- Streamlit Community Cloud (alternate UI only)
- Auth, rate limiting, or API keys for public `/recommend`
- Multi-region or horizontal scaling

---

## 11. Quick reference commands

```powershell
# Local API (dev)
.\.venv\Scripts\Activate.ps1
python -m src.api

# Local web (dev)
cd web
npm run dev

# Build processed cache before thinking about volumes / first boot
python -m src.ingestion.summarize

# Production-shaped API listen (what Railway should run)
uvicorn src.api.app:app --host 0.0.0.0 --port 8000
```

Public smoke tests after deploy:

```powershell
curl https://<name>.up.railway.app/health
curl https://<name>.up.railway.app/catalog
```
