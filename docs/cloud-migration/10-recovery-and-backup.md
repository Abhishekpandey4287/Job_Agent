# Phase 8 — Recovery and Backup

## What must survive restarts

- `data/job_agent.db` (SQLite agent tracker — never recreate on startup)
- `data/resume/profiles/**`
- `output/**`
- `logs/executions/**`
- PostgreSQL volume `pgdata`

## Backup (manual, free)

```bash
# From project root while stack is stopped or briefly quiesced
TS=$(date +%Y%m%d-%H%M%S)
mkdir -p backups/$TS
cp -a data backups/$TS/
cp -a output backups/$TS/
docker compose exec -T postgres pg_dump -U jobagent jobagent > backups/$TS/platform.sql
```

Store backups off-machine periodically.

## Restore

1. Stop stack: `docker compose down`
2. Restore `data/` and `output/` directories
3. Restore Postgres: `cat backups/.../platform.sql | docker compose exec -T postgres psql -U jobagent jobagent`
4. `docker compose up -d`

## Execution recovery

- Worker heartbeats every ~2s while process runs
- Spring reconciler every 30s marks stale RUNNING → INTERRUPTED / TIMED_OUT
- **No automatic rerun** of interrupted jobs (avoids duplicate Excel/SQLite side effects)
- Re-run manually from Agents UI after checking outputs

## Worker / backend restart

- In-memory worker executions reset; Spring marks stale RUNNING as INTERRUPTED via heartbeat loss
- Postgres execution history remains
- SQLite and files on bind mounts remain

## Profile deletion safety

Worker moves folders to `.backup-<folder>-<timestamp>` under profiles dir before delete.
