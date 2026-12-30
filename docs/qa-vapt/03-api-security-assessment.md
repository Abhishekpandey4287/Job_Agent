# API Security Assessment

## Surface

### Spring Boot (public via frontend/nginx)

| Method | Path | Auth |
|--------|------|------|
| POST | `/api/auth/login` | Public + rate limit |
| GET | `/api/auth/me` | JWT |
| GET | `/api/health` | Public |
| * | `/api/agents`, `/executions/*`, `/jobs`, `/profiles`, `/files`, `/scheduler`, `/dashboard` | JWT |

### Python worker (Compose: **not published**; internal `jobnet` only)

All mutating routes require `X-Worker-Token` (constant-time compare).

## Findings addressed this phase

| ID | Issue | Severity | Status |
|----|-------|----------|--------|
| API-01 | Login lacked rate limiting | High | Fixed — `LoginRateLimiter` (8/5min) |
| API-02 | CORS `*` + credentials | High | Fixed — explicit localhost origins |
| API-03 | Weak default secrets silent in prod | High | Fixed — `SecurityStartupValidator` + `ENFORCE_STRONG_SECRETS` |
| API-04 | Worker token `!=` compare | Medium | Fixed — `secrets.compare_digest` |
| API-05 | Arbitrary agentId | Critical | Already allowlisted; regression test added |
| API-06 | File path traversal / TeX write18 | High | Fixed — Spring + Python hardening |
| API-07 | SQLite path via `/api/files` | High | Fixed — explicit block `data/job_agent.db` |

## Residual

| ID | Issue | Severity | Plan |
|----|-------|----------|------|
| API-R1 | No JWT revoke/blacklist on logout | Low | Documented; short JWT TTL (24h) |
| API-R2 | Worker health public on container network | Low | Acceptable; not host-published |
| API-R3 | Full Compose auth E2E not run | — | Requires Docker Desktop |

## Injection

- Command: allowlist + argv list (no `shell=True`) — verified in `executor.py` + tests
- SQL: worker uses bound parameters in `reads.py`
- No user-controlled URL fetch from Spring file APIs (SSRF low risk on that surface)
