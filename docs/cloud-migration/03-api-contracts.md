# Phase 2 — API Contracts

Base URL (local Compose): `http://localhost:8080/api`  
Auth: `Authorization: Bearer <JWT>` except `/api/auth/login` and `/api/health`.

Internal worker base: `http://python-worker:8090` with header `X-Worker-Token: <WORKER_SHARED_SECRET>`.

---

## Spring Boot — public API

### Auth

| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/api/auth/login` | `{username, password}` | `{accessToken, expiresIn}` |
| GET | `/api/auth/me` | — | `{username, roles}` |

### Health

| Method | Path | Response |
|--------|------|----------|
| GET | `/api/health` | `{status, worker, browser, postgres}` |

### Dashboard

| Method | Path | Response |
|--------|------|----------|
| GET | `/api/dashboard/stats` | Counts: jobs total/today, android/backend matches, applications, interviews, offers, agent statuses, last/next run, recent activities, latest excel/resumes |

### Agents / executions

| Method | Path | Notes |
|--------|------|-------|
| GET | `/api/agents` | List agentId, description, exclusivity |
| POST | `/api/agents/{agentId}/start` | Returns `{executionId}` immediately |
| POST | `/api/executions/{id}/cancel` | Graceful cancel |
| GET | `/api/executions/{id}` | Status, timestamps, error, logPath, heartbeat |
| GET | `/api/executions/{id}/logs` | Plain text or SSE |
| GET | `/api/executions` | History filter by agentId/status |

Statuses: `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `INTERRUPTED`, `TIMED_OUT`, `SKIPPED`.

### Jobs (proxied read-only from worker)

| Method | Path |
|--------|------|
| GET | `/api/jobs?minScore=&status=&company=&limit=` |
| GET | `/api/jobs/{jobId}` |

### Profiles

| Method | Path |
|--------|------|
| GET | `/api/profiles` |
| POST | `/api/profiles` | Create folder `N-Name` + files |
| PUT | `/api/profiles/{id}` | Enable/disable, priority, config |
| POST | `/api/profiles/{id}/files` | Upload `.json` / `.tex` / `.pdf` |
| GET | `/api/profiles/{id}/files/{name}` | Download |
| DELETE | `/api/profiles/{id}` | Requires `?confirm=true` |

### Files

| Method | Path |
|--------|------|
| GET | `/api/files?path=` | List under allowlisted roots (`output/`, `data/resume/`) |
| GET | `/api/files/download?path=` | Download |
| POST | `/api/files/upload?path=` | Upload with type/size validation |

### Scheduler

| Method | Path |
|--------|------|
| GET | `/api/scheduler` | `{enabled, cron, zone, nextRun, lastRun}` |
| PUT | `/api/scheduler` | `{enabled: boolean}` |

---

## Python worker — internal API

| Method | Path | Notes |
|--------|------|-------|
| GET | `/health` | `{ok, browserReachable, sqliteOk}` |
| POST | `/executions` | `{executionId, agentId, args?}` start async |
| GET | `/executions/{id}` | Local process state + heartbeatAt |
| GET | `/executions/{id}/logs` | Tail log file |
| POST | `/executions/{id}/cancel` | SIGTERM process group |
| GET | `/jobs` | Read-only SQLite query |
| GET | `/jobs/{jobId}` | Read-only |
| GET | `/profiles` | Scan `data/resume/profiles` |
| POST | `/profiles` | Create profile dir |
| PUT | `/profiles/{id}` | Update profile.json / flags |
| POST | `/profiles/{id}/files` | Multipart upload |
| DELETE | `/profiles/{id}` | Backup then delete |

Worker never accepts arbitrary shell. Agent IDs must match allowlist.
