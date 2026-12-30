# Phase 8 — Deployment (Docker Compose)

## Prerequisites

- Docker Engine + Docker Compose v2
- Existing `data/`, `output/`, `logs/` directories (bind-mounted; never recreated empty over history)

## First-time local bring-up

```bash
cd /path/to/job
cp .env.platform.example .env.platform
# Edit ADMIN_PASSWORD, JWT_SECRET, WORKER_SHARED_SECRET, POSTGRES_PASSWORD

mkdir -p data output logs/executions
docker compose --env-file .env.platform up --build
```

Services:

| URL | Service |
|-----|---------|
| http://localhost:5174 | React UI (nginx → backend) |
| http://localhost:8080/api/health | Spring Boot |
| (internal) python-worker:8090 | Agent runner |
| (internal) browser-worker:3000 | Playwright server |
| (internal) postgres:5432 | Platform DB |

Login with `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env.platform`.

## Important hosting note

**Docker Compose on your Mac is not “Mac-off” public hosting.**  
For always-on remote access you must later run the same Compose stack on an independently powered Linux host (or free-tier VM). This project intentionally avoids mandatory paid cloud vendors.

## Free hosting options (document only; not required)

- Oracle Cloud free Ampere VM
- Google Cloud free e2-micro (regional limits)
- Any free/cheap VPS you choose later

Copy the repo + `.env.platform` (secrets via env, not git) and run the same `docker compose up -d`.

## Volumes / persistence

- `./data` → SQLite + resume profiles (Python sole SQLite writer)
- `./output` → Excel/PDF/JSON
- `./logs` → execution logs
- Docker volume `pgdata` → PostgreSQL

## Health checks

Compose defines healthchecks for postgres, browser-worker, python-worker, backend. Backend waits for worker health before accepting traffic.
