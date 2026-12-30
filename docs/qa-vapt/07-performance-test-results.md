# Performance Test Results

**Context:** Private single-user app; no paid load tools.

## Executed

| Test | Result |
|------|--------|
| Worker TestClient auth round-trips | Sub-second locally |
| Security unit suite (15 tests) | ~0.4s |
| Matching regression | ~0.4s |

## Not executed (Docker down)

| Test | Expected approach when Docker is up |
|------|-------------------------------------|
| Concurrent dashboard GETs | `ab`/`hey` against `/api/dashboard/stats` with JWT |
| Long discovery run memory | `docker stats` during `full_pipeline` |
| Browser parallel tabs | Observe browser-worker RSS with 5 portals |
| SQLite write lock under discovery | Single writer already; monitor lock errors in logs |

## Guidance limits (single user)

- One exclusive agent execution at a time (enforced)
- Browser worker memory limit hint: 2G
- Python worker memory hint: 2G
- Login: max 8 failures / 5 minutes / username
