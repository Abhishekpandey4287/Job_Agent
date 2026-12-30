# Job Agent Cloud Platform

Docker Compose stack wrapping the existing Python agents.

| Path | Role |
|------|------|
| `backend/` | Spring Boot API (JWT, orchestration, schedule) |
| `frontend/` | React management UI |
| `browser-worker/` | Self-hosted Playwright Chromium server |
| `python_worker/Dockerfile` | Image for `job_platform` worker |
| `../job_platform/` | Allowlisted FastAPI worker (Python package) |

See `docs/cloud-migration/` for audit, architecture, deployment, and cost inventory.

```bash
cp .env.platform.example .env.platform
docker compose --env-file .env.platform up --build
# UI: http://localhost:5174
```
