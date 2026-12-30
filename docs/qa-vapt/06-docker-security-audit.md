# Docker Security Audit

**Method:** Static review of `docker-compose.yml` and Dockerfiles (daemon unavailable for runtime/Trivy).

## Positive controls

| Control | Status |
|---------|--------|
| Postgres not published to host | Pass |
| python-worker 8090 not published | Pass |
| browser-worker 3000 not published | Pass |
| Only frontend `:5174` and backend `:8080` published | Pass |
| Healthchecks defined | Pass |
| Bind mounts for data/output/logs | Pass |
| Memory limits added (deploy.resources) | Pass (Compose v2/swarm-aware; ignored on some engines — still documented intent) |

## Findings

| ID | Issue | Severity | Remediation | Status |
|----|-------|----------|-------------|--------|
| DOC-01 | Default weak env secrets in compose defaults | High | Validator + docs; change `.env.platform` | Mitigated |
| DOC-02 | Backend/python often run as root in images | Medium | Document; harden images to non-root in follow-up | Open |
| DOC-03 | No read-only rootfs (TeX/Playwright need writes) | Low | Accept with volume isolation | Accepted |
| DOC-04 | Trivy not executed | — | Blocker for full release gate until Docker up | Open |

## Network diagram (intended)

```
Internet/LAN → frontend:80 → backend:8080 → python-worker:8090
                                         ↘ browser-worker:3000
                              postgres:5432 (internal)
```
