# AI-Powered Job Search Agent

Personal job-search toolkit for **any role you define with a resume profile** (India-focused by default). Discovers jobs, scores them against your resume profiles, tailors truthful resumes, and prepares referral outreach.

> **Status:** Solid for local / single-operator use. The Docker Compose platform is **not** production-ready for internet exposure until Compose E2E and strong secrets pass — see `docs/qa-vapt/10-final-release-readiness.md`.

## What it does

- **Multi-source discovery** — Public APIs (Adzuna, JSearch, Remotive, …), ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters), optional browser portals
- **Resume-aware matching** — Transparent 0–100 scoring (skills, experience, seniority, location)
- **Truthful resume tailoring** — LLM reorders/rephrases only content from your master resume; fact validation blocks fabricated skills
- **LaTeX/PDF generation** — ATS-friendly resumes
- **Excel reports** — Daily `android_backend_jobs_YYYY-MM-DD.xlsx` with links
- **Application tracker** — Status lifecycle for **manual** apply (no auto-submit to portals)
- **Referral research** — Hunter.io / public web contacts (no LinkedIn login scraping)
- **Daily automation** — Morning search at **07:45 Asia/Kolkata** (local launchd or Compose scheduler)

## What it does *not* do

- **Does not auto-apply** — “Prepare to apply” marks status and opens the application URL; you submit on the portal
- **Does not scrape LinkedIn via Brave CDP** — LinkedIn jobs are optional via Apify (`APIFY_LINKEDIN_ENABLED`); Brave portals are Indeed, Glassdoor, Wellfound, Naukri
- **Does not bypass CAPTCHA / ToS** — blocked portals are skipped

## Canonical morning path

```bash
# Morning run at 07:45 or manual invocation of this script uses all valid profiles
./scripts/run_morning.sh
# Direct invocation respects the profile switches in .env
python scripts/run_full_search.py --with-resume --skip-referral
```

Also available:

```bash
python -m job_agent search          # same agent orchestrator as above
python scripts/run_browser_discovery.py   # discovery with Brave CDP probe
```

## Brave Browser Discovery (optional, local Mac)

Uses your Brave **Switch** profile (`Profile 2`) for **read-only** discovery on: Indeed, Glassdoor, Wellfound, Naukri.

```bash
./scripts/start_brave_debug.sh
python scripts/run_browser_discovery.py
```

Or set `BRAVE_CDP_URL=http://127.0.0.1:9222`. The browser never clicks Apply/Submit.

## Quick Start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # add Adzuna and/or RapidAPI keys; optional Gemini/Groq
python scripts/run_full_search.py --with-resume --skip-referral
```

Output: `./output/YYYY-MM-DD/android_backend_jobs_YYYY-MM-DD.xlsx` plus resumes under `resumes/`.

### Local API + legacy dashboard

```bash
python -m job_agent serve          # http://localhost:8000
cd frontend && npm install && npm run dev   # http://localhost:5173
```

### Platform (Compose)

```bash
cp .env.platform.example .env.platform   # rotate all secrets; set ENFORCE_STRONG_SECRETS=true for deploy
docker compose --env-file .env.platform up --build
# UI: http://localhost:5174
```

## Architecture

```
Discovery (APIs + ATS + optional browser)
    → Normalize / dedupe / history + company cool-down
    → Multi-profile match scoring
    → Excel + top_matches.json + source_coverage.json
    → Resume tailor (truth-validated) → LaTeX/PDF
    → Optional referral agent (Hunter budget-aware)
    → Tracker statuses (manual apply assist)
```

## Match Scoring

| Category | Weight |
|----------|--------|
| Technical Skills | 35 pts |
| Experience | 20 pts |
| Role Alignment | 20 pts |
| Seniority | 10 pts |
| Location | 10 pts |
| Industry/Domain | 5 pts |

| Score | Category |
|-------|----------|
| 90–100 | Excellent |
| 80–89 | Strong |
| 70–79 | Good |
| 60–69 | Moderate |
| < 60 | Weak |

## Configuration (selected)

| Setting | Default | Description |
|---------|---------|-------------|
| `RESUME_GENERATION_THRESHOLD` | 75 | Min score to generate tailored resume |
| `TOP_JOBS_COUNT` | 0 | Cap on Excel rows (`0` = no cap; use with priority score) |
| `TOP_JOBS_PRIORITY_SCORE` | 70 | Min score to include in Excel |
| `MAX_JOB_AGE_DAYS` | 3 | Only match jobs posted in the last 72 hours. Exclude missing and future dates. |
| `JOB_RECENCY_HOURS` | 24 | Prefer jobs posted within this window |
| `DAILY_SEARCH_TIME` | 07:45 | Morning search (Asia/Kolkata); Compose cron matches |
| `COMPANY_COOLDOWN_DAYS` | 90 | Suppress re-listing after applied/rejected |
| `REQUIRE_APPROVAL_BEFORE_APPLY` | true | Must approve before `APPLICATION_STARTED` |

## Application workflow (manual)

```
DISCOVERED → MATCHED → RESUME_GENERATED → READY_TO_APPLY
  → APPLICATION_STARTED (prepare checklist) → APPLIED → INTERVIEW / REJECTED / OFFER
```

Use **Prepare to apply** (opens URL + checklist). Mark **Applied** yourself after you submit on the portal.

## Search by resume profile

Create one numbered folder per role under `data/resume/profiles/`. For example,
`1-AI/master.tex`, `2-Android/master.tex`, and `3-Backend/master.tex`. The next
profile load creates missing `master_resume.json` and `profile.json` files.
Lower numbers rank first among jobs that meet the score threshold.
See the [profile guide](data/resume/profiles/README.md) for template and priority details.

With `PROFILE_BASED_AGENT=true`, only explicitly enabled profiles participate.
For example, `PROFILE_AI=true` and `PROFILE_ANDROID=false` enable AI and skip
Android. Set `PROFILE_BASED_AGENT=false` to use every valid profile.
The existing Excel filename stays the same for compatibility with downstream agents.

Discovery filters unidentified employers, direct messaging links and common
recruitment payment requests. This screening cannot verify every employer.
Use `EXCLUDED_COMPANIES` for blocked names or set `TRUSTED_COMPANIES` to a
comma-separated list of exact company names to restrict results further.

## Tests

```bash
pytest tests/ -v
```

## Security

- Secrets via `.env` / `.env.platform` (gitignored)
- Worker agent IDs allowlisted; file paths hardened
- No CAPTCHA bypass
- Set `ENFORCE_STRONG_SECRETS=true` before any network-exposed deploy
