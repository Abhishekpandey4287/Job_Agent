# Phase 2 — Database Design

## Ownership summary

| Database | Engine | Writer | Purpose |
|----------|--------|--------|---------|
| Platform | PostgreSQL 16 | Spring Boot | Auth, executions, schedules, audit, file metadata |
| Agent tracker | SQLite | Python worker **only** | Jobs, pipeline_runs, app_config |

Spring Boot **must not** open SQLite for write (or preferably at all). Job reads go through the Python worker.

---

## PostgreSQL entities

### users
- `id` UUID PK
- `username` UNIQUE
- `password_hash`
- `roles` (e.g. `ROLE_ADMIN`)
- `created_at`, `updated_at`

### agent_executions
- `id` UUID PK (`executionId`)
- `agent_id` VARCHAR
- `status` VARCHAR (QUEUED/RUNNING/COMPLETED/FAILED/CANCELLED/INTERRUPTED/TIMED_OUT/SKIPPED)
- `started_at`, `ended_at`
- `duration_ms`
- `error_message` TEXT
- `log_path`
- `worker_id`
- `heartbeat_at`
- `skip_reason` (for SKIPPED schedule)
- `created_at`, `updated_at`

### agent_execution_logs (optional index)
- `id` BIGSERIAL
- `execution_id` FK
- `line_no`
- `message` (or store file-only and keep metadata here)

### scheduled_jobs
- `id` PK
- `name` (e.g. `morning_full_pipeline`)
- `cron_expression`
- `zone` (`Asia/Kolkata`)
- `enabled`
- `last_execution_id`
- `next_run_at`

### resume_profiles (mirror metadata only)
- `id` VARCHAR (folder id, e.g. `android`, `backend`)
- `folder_name` (`1-Android`)
- `priority` INT
- `enabled` BOOLEAN
- `updated_at`
- **Source of truth for Python remains the filesystem** under `data/resume/profiles/`.

### uploaded_files
- `id` UUID
- `relative_path`
- `content_type`
- `size_bytes`
- `uploaded_at`
- `uploaded_by`

### system_configuration
- `key`, `value`, `updated_at`

### audit_logs
- `id` BIGSERIAL
- `actor`
- `action`
- `resource`
- `details` JSON/TEXT
- `created_at`

---

## SQLite (unchanged)

Tables `jobs`, `pipeline_runs`, `app_config` as defined in `job_agent/database/models.py`.

Rules:
1. Never migrate to PostgreSQL in this project.
2. Never recreate on container start.
3. Persist via Docker volume on `./data`.
4. Backup before upgrades (`10-recovery-and-backup.md`).
5. Single writer: Python agent process / worker.

---

## Flyway / Liquibase

Spring Boot uses Flyway migrations under `platform/backend/src/main/resources/db/migration/` for PostgreSQL only.
