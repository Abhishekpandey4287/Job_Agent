# Phase 9 — E2E / Regression Checklist

Record results as you validate. Status legend: PASS / FAIL / SKIPPED.

## Automated checks already run (2026-11-05)

| Check | Status | Notes |
|-------|--------|-------|
| `job_platform` allowlist unit tests | PASS | Canonical argv for `full_pipeline` |
| Existing matching / job_ids tests | PASS | 14 passed (regression) |
| Cloud session + CloudBrowserAdapter import | PASS | |
| Docs 01–10 present under `docs/cloud-migration/` | PASS | |
| `docker compose build` | SKIPPED | Docker daemon not running on build host |

## Infrastructure

| Check | Status | Notes |
|-------|--------|-------|
| `docker compose up --build` starts all services | | |
| `/api/health` returns UP + worker ok | | |
| browser-worker reachable from python-worker | | |
| Postgres migrations applied | | |
| Login with admin credentials | | |
| JWT protects `/api/agents` | | |

## Agents (allowlist)

| Check | Status | Notes |
|-------|--------|-------|
| Start `discovery` returns executionId | | |
| Logs stream / poll | | |
| Duplicate start returns 409 | | |
| Cancel sets CANCELLED | | |
| Kill worker mid-run → Spring shows INTERRUPTED/TIMED_OUT (not stuck RUNNING) | | |
| `full_pipeline` = `run_full_search.py --with-resume --skip-referral` | | |
| `referral` independent of morning | | |
| ~~`product_java` runs~~ | N/A | Removed — not in allowlist |

## Browser independence

| Check | Status | Notes |
|-------|--------|-------|
| Cloud path does not call start_brave_debug.sh | | |
| `BROWSER_WS_ENDPOINT` connect works | | |
| CAPTCHA/login → blocked logged, other sources continue | | |
| Local Mac Brave path still works with cloud flags off | | |

## Data / files

| Check | Status | Notes |
|-------|--------|-------|
| SQLite only written by Python agents | | |
| Jobs UI reads via worker | | |
| Profiles list shows 1-Android / 2-Backend | | |
| Create/toggle/delete profile (with confirm) | | |
| Upload master_resume.json with backup | | |
| Download Excel/PDF from Files UI | | |
| Restart containers → data/output/logs persist | | |

## Schedule

| Check | Status | Notes |
|-------|--------|-------|
| Scheduler metadata shows 07:45 Asia/Kolkata | | |
| Worker down → SKIPPED execution recorded (not silent success) | | |

## Regression vs local Python

| Check | Status | Notes |
|-------|--------|-------|
| Scoring weights unchanged | | |
| Dual-track Excel headers unchanged | | |
| Local `scripts/run_full_search.py` still runs on Mac | | |

## Acceptance mapping

See plan § Final acceptance criteria — all must PASS before declaring complete.
