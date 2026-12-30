# Phase 2 — Target Architecture

## Goals

- Remotely manage the **existing** Python job-hunting agents via a website.
- No rewrite of matching, scoring, Excel formats, referral logic, or SQLite schema.
- Zero mandatory paid infrastructure; portable Docker Compose.
- Cloud path independent of Mac Brave/CDP.

## Component diagram

```
Any browser → React (platform/frontend)
                → Spring Boot (platform/backend) + PostgreSQL
                     → Python worker HTTP (allowlisted agents)
                          → Existing job_agent / scripts
                          → Playwright connect(BROWSER_WS_ENDPOINT)
                               → browser-worker (Chromium)
                     → Shared volumes: data/, output/, logs/
```

## Services

| Service | Tech | Responsibility |
|---------|------|----------------|
| `frontend` | React + Nginx | SaaS dashboard |
| `backend` | Spring Boot 3 / Java 21 | Auth, APIs, orchestration, schedule |
| `python-worker` | FastAPI + existing Python | Sole SQLite writer; run agents |
| `browser-worker` | Playwright Chromium | Remote browser for portals / JD enrich |
| `postgres` | PostgreSQL 16 | Platform metadata only |

## Data ownership

| Store | Owner | Contents |
|-------|-------|----------|
| PostgreSQL | Spring | Users, AgentExecution, schedules, audit, file metadata mirrors |
| SQLite `data/job_agent.db` | Python only | Jobs, pipeline_runs, app_config |
| Volumes | Both (files) | Profiles, output, execution logs |

## Agent allowlist

| agentId | Exact command |
|---------|---------------|
| `full_pipeline` | `python scripts/run_full_search.py --with-resume --skip-referral` |
| `discovery` | `python scripts/run_full_search.py --skip-referral` (no resume) |
| `resume` | `python scripts/run_resume_agent.py --yes` |
| `referral` | `python scripts/run_referral_agent.py --yes` |

Morning schedule calls **only** `full_pipeline`.

## Justified Python touch points

| File | Change | Why |
|------|--------|-----|
| `job_agent/config.py` | Add `cloud_browser_enabled`, `browser_ws_endpoint` | Cloud browser config |
| `job_agent/discovery/browser/cloud_session.py` | **New** Playwright `connect()` session | Replace Brave for cloud |
| `job_agent/discovery/catalog.py` | Prefer cloud session when `BROWSER_WS_ENDPOINT` set | Avoid Brave in cloud |
| `job_agent/discovery/browser/jd_enricher.py` | Use cloud session factory when configured | JD enrich without Brave |
| `job_platform/*` | **New** Python worker package (avoid stdlib name `platform`) | Orchestration wrapper only |
| `platform/python_worker/Dockerfile` | Docker image for worker | Builds with repo COPY |

Local Mac Brave path remains when cloud flags are unset.

## Execution reliability

Statuses: `QUEUED | RUNNING | COMPLETED | FAILED | CANCELLED | INTERRUPTED | TIMED_OUT`

Worker heartbeats → Spring stale detector. No auto-rerun without duplicate-risk check. Exclusive lock per agentId.

## Scheduling

`@Scheduled(cron = "0 45 7 * * *", zone = "Asia/Kolkata")` → health checks → `full_pipeline` or record skipped.

## Repo layout (implemented)

```
docker-compose.yml
.env.platform.example
job_platform/                 # FastAPI worker package
platform/
  backend/                    # Spring Boot
  frontend/                   # React SaaS UI
  browser-worker/             # Playwright server image
  python_worker/Dockerfile
docs/cloud-migration/01..10
job_agent/ …                  # preserved agents
```

## Non-goals

- Rewriting agents in Java
- Migrating SQLite to Postgres
- Paid browser SaaS
- LinkedIn login automation
- Auto-apply without approval
