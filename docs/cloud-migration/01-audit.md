# Phase 1 — Repository Audit

**Date:** 2026-11-05  
**Scope:** Read-only inspection of `/Users/abhishekpandey/Downloads/job`  
**Purpose:** Inventory the existing Job Hunting Agent ecosystem before cloud migration. No agent business logic was changed during this audit.

---

## 1. Current architecture (local Mac)

```
launchd (07:45 IST) + wake watcher
        │
        ▼
scripts/run_morning.sh  (caffeinate)
        │
        ├── scripts/start_brave_debug.sh  → Brave Switch Profile 2, CDP :9222
        └── scripts/run_full_search.py --with-resume --skip-referral
                │
                ├── run_discovery()  (catalog parallel collectors)
                │     ├── API / ATS / SerpAPI / web_search / Apify
                │     └── Brave multi-tab portals OR public Chromium fallback
                ├── Excel dual-track + SQLite upsert + top_matches.json
                └── scripts/run_resume_agent.py  (optional JD enrich via Brave)
```

**Canonical morning path:** `scripts/run_full_search.py --with-resume --skip-referral`  
**Also agent-backed:** `python -m job_agent search`, `scripts/run_browser_discovery.py`, FastAPI `POST /api/pipeline/run` (orchestrator wrappers; not a second pipeline).

---

## 2. Agent inventory

| Agent ID | Entry point | Role | Browser dependency |
|----------|-------------|------|--------------------|
| `full_pipeline` | `scripts/run_full_search.py --with-resume --skip-referral` | Morning workflow | Brave CDP preferred; public Chromium fallback |
| `discovery` | `job_agent.discovery.orchestrator.run_discovery` via full search | Multi-source discover + score + Excel | Same as above |
| `resume` | `scripts/run_resume_agent.py` | Tailored TEX/PDF + cover letters | Optional Brave JD enrich |
| `referral` | `scripts/run_referral_agent.py` | Contacts + notes Excel/MD | None (Hunter + public web) |

**Removed:** `product_java` / `product_java_scan` (not in allowlist; do not reintroduce without a real module).

**Local-only helpers (agent-backed; not Compose defaults):**

- `python -m job_agent search` / `serve` (APScheduler at `DAILY_SEARCH_TIME`)
- `scripts/run_browser_discovery.py` (CDP probe → DiscoveryAgent)
- `job_agent.pipeline.daily_pipeline.DailyPipeline` (thin orchestrator shim)

---

## 3. Package map (`job_agent/`)

| Package | Responsibility |
|---------|----------------|
| `discovery/` | Collectors, catalog, orchestrator, Brave/public browser |
| `matching/` | Scorer, multi-profile, dual-track, skill intelligence |
| `profiles/` | Auto-discover `data/resume/profiles/*` |
| `resume/` | Parser, latex generator, resume agent |
| `export/` | Dual-track Excel, history filter |
| `outreach/` | Referral research, Hunter, (legacy Brave LinkedIn) |
| `database/` | SQLite models + repository |
| `ai/` | LLM service (Gemini/Groq/Cerebras) |
| `api/` | Legacy FastAPI dashboard API |
| `pipeline/` | Thin DailyPipeline shim → agents |
| `scheduler/` | APScheduler → agent orchestrator |
| `application/` | Application status manager |
| `notifications/` | Email/Telegram/Slack |

Additional: `frontend/` (legacy Vite React companion), `scripts/` (ops entry points).

---

## 4. Discovery source inventory

### Registered API (`catalog.API_WEBSITES`)

| Source | Fetch | Keys | Class |
|--------|-------|------|-------|
| remotive | HTTP API | `REMOTIVE_ENABLED` | A |
| arbeitnow | HTTP API | `ARBEITNOW_ENABLED` | A |
| remoteok | HTTP API | `ENABLE_REMOTEOK` | A |
| himalayas | HTTP API | `ENABLE_HIMALAYAS` | A |
| weworkremotely | RSS HTTP | `ENABLE_WWR` | B |
| adzuna | Official API | `ADZUNA_APP_ID/KEY` | A |
| jsearch | RapidAPI | `RAPIDAPI_KEY` | A |

### Registered ATS (`catalog.ATS_WEBSITES`)

greenhouse, lever, ashby, smartrecruiters — board lists from env or `data/discovery/company_boards.json`.

### Custom collectors

| Source | Notes | Class |
|--------|-------|-------|
| web_search | DuckDuckGo HTML | B |
| serpapi_google_jobs | SerpAPI | A (paid optional) |
| apify_linkedin | Apify actor; default **disabled** | A (paid optional) |
| browser | Brave CDP if available, else public Chromium | C/D |

### Browser portals (`browser/portals.py`)

indeed, naukri, wellfound, instahyre, cutshort, hirist, iimjobs, shine, timesjobs, foundit, glassdoor.

`PUBLIC_BROWSER_SITES` (no-login fallback): indeed, cutshort, wellfound, foundit, glassdoor.

**Unregistered but implemented:** `JobicyAdapter` in `jobicy.py`.

**Classification legend:** A = Official API, B = Direct HTTP, C = JS rendering, D = Auth-restricted, E = Unsupported.

---

## 5. Browser / Brave dependency inventory

| Artifact | Role |
|----------|------|
| `scripts/start_brave_debug.sh` | Launch Brave Profile 2 with `--remote-debugging-port=9222` |
| `job_agent/discovery/browser/brave_session.py` | Playwright `connect_over_cdp` or persistent Brave profile |
| `job_agent/discovery/brave_browser.py` | Multi-tab portal search |
| `job_agent/discovery/public_browser.py` | Headless Chromium fallback |
| `job_agent/discovery/browser/jd_enricher.py` | Opens JDs via BraveSession |
| Env | `BRAVE_*`, `BROWSER_PARALLEL_TABS`, `BRAVE_CDP_URL` |

Hardcoded Mac paths: `/Applications/Brave Browser.app/...`, `~/Library/Application Support/BraveSoftware/Brave-Browser`.

**Cloud requirement:** Replace with Playwright `chromium.connect(BROWSER_WS_ENDPOINT)` to a Docker browser-worker. No local Brave/CDP/9222/cookies.

---

## 6. Entry-point script inventory

| Script | Purpose |
|--------|---------|
| `run_full_search.py` | Canonical discovery + Excel (+ optional resume/referral flags) |
| `run_resume_agent.py` | Resume generation |
| `run_referral_agent.py` | Referral research |
| `run_linkedin_outreach.py` | Alias → referral agent |
| `run_morning.sh` | Brave + full search (Mac) |
| `start_brave_debug.sh` | CDP Brave (Mac) |
| `morning_*.sh`, `*.plist` | launchd scheduling (Mac) |
| Utilities | `rescore_excel.py`, `fix_job_ids.py`, `refit_resume_pdfs.py`, etc. |

CLI: `python -m job_agent search|serve` (agent orchestrator).

---

## 7. Environment variable inventory (grouped)

See `.env.example` and `job_agent/config.py`.

- **LLM:** `LLM_PROVIDER_ORDER`, `GEMINI_*`, `GROQ_*`, `CEREBRAS_*`, pacing/retries
- **Job APIs:** Adzuna, RapidAPI/JSearch, SerpAPI, Apify, Remotive/Arbeitnow toggles, ATS board lists, web search
- **Hunter/referral:** `HUNTER_*`, `LINKEDIN_OUTREACH_*`
- **Paths/DB:** `DATABASE_URL`, resume paths, `RESUME_PROFILES_DIR`, `LOG_*`, output dir
- **Search/match/profiles:** thresholds, locations, `PROFILE_*` toggles
- **Notifications / apply / server:** SMTP, Telegram, Slack, API host/CORS
- **Brave:** full `BRAVE_*` block
- **LaTeX:** `LATEX_COMPILER`, `COMPILE_PDF`

---

## 8. Database inventory

**SQLite:** `data/job_agent.db` (`DATABASE_URL=sqlite:///./data/job_agent.db`)

| Table | Purpose |
|-------|---------|
| `jobs` | Discovery + match + application lifecycle |
| `pipeline_runs` | Run metrics |
| `app_config` | Key/value overrides |

**Ownership after migration:** Python remains sole writer. Spring Boot must not write this DB. No migration to PostgreSQL in this project.

---

## 9. File storage inventory

```
data/
  job_agent.db
  discovery/company_boards.json
  resume/profiles/{1-Android,2-Backend}/  # master_resume.json, master.tex, profile.json
  hunter_usage.json
output/YYYY-MM-DD/
  android_backend_jobs_YYYY-MM-DD.xlsx
  top_matches.json
  source_coverage.json
  resumes/{1-Android|2-Backend}/<Company>/
  referral_profiles.xlsx|md   # when referral run
logs/
  job_agent.log
  morning-YYYY-MM-DD.log
  executions/state.json       # durable worker execution registry
```

---

## 10. Scheduling inventory (local)

| Mechanism | When | Action |
|-----------|------|--------|
| launchd `com.abhishek.jobsearch.morning` | 07:45 | `morning_if_due.sh` → Terminal → `run_morning.sh` |
| launchd wake watcher | KeepAlive | Catch post-sleep runs |
| APScheduler in `serve` | `DAILY_SEARCH_TIME` | Legacy `DailyPipeline` |

**Cloud replacement:** Spring `@Scheduled(cron="0 45 7 * * *", zone="Asia/Kolkata")` → `full_pipeline` allowlisted execution.

---

## 11. Frontend inventory (legacy)

`frontend/` — React 18 + Vite, proxies `/api` → FastAPI `:8000`. Overview, jobs, apply, master resume. Does **not** expose referral, product Java, or Brave controls. Cloud UI will be a new `platform/frontend` SaaS app.

---

## 12. Mac-specific dependencies

Brave binary + profile, CDP localhost, `osascript`, `caffeinate`, TinyTeX/MacTeX paths, launchd Aqua session, `open -a Terminal`, `~/Library/Application Support/job-search/` marks.

Must not appear in production containers.

---

## 13. Cloud migration risks

1. Auth-portal coverage loss without Switch cookies (Naukri, Instahyre, etc.).
2. Higher CAPTCHA rate on headless Chromium.
3. JD enrich quality drop if browser-worker blocked.
4. TeX must be installed in python-worker image.
5. Stale `RUNNING` executions without heartbeats.
6. SQLite corruption if Spring writes concurrently.
7. Accidental use of non-allowlisted scripts as cloud morning path (allowlist is `run_full_search.py` only).

---

## 14. Frozen contracts (do not change)

- Match scoring weights and category cutoffs
- Dual-track Excel headers / `android_backend_jobs_*.xlsx` shape
- SQLite schema for agent tracker
- Profile folder naming (`N-Name`) and `master_resume.json` structure
- Referral Excel/Markdown outputs
- Canonical script arguments for morning and referral

---

## 15. Audit conclusion

The ecosystem is production-capable on a Mac with Brave CDP. Cloud migration is an **infrastructure wrap**: Docker Compose + Spring Boot orchestration + React UI + Python worker allowlist + self-hosted Playwright Chromium, preserving existing agents and SQLite ownership.
