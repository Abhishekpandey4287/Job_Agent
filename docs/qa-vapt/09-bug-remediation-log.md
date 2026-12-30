# Bug Remediation Log

| ID | Description | Component | Severity | Root cause | Fix | Retest | Status |
|----|-------------|-----------|----------|------------|-----|--------|--------|
| BUG-001 | No login rate limiting | Spring Auth | High | Missing throttle | `LoginRateLimiter` + AuthController | Code review | Fixed |
| BUG-002 | CORS allow-all with credentials | Spring Security | High | Dev convenience | Explicit origins | Code review | Fixed |
| BUG-003 | Weak secrets allowed silently | Spring/Worker | High | Defaults in compose | `SecurityStartupValidator`, worker startup check, `ENFORCE_STRONG_SECRETS` | Code review | Fixed |
| BUG-004 | Worker token timing-unsafe compare | Python worker | Medium | `!=` | `secrets.compare_digest` | TestClient | Fixed |
| BUG-005 | Profile/folder path traversal | Python reads | High | Weak validation | `security_files.py` + resolve_under | pytest PASS | Fixed |
| BUG-006 | TeX `\write18` upload | Python/Spring files | High | No content filter | Deny-list + `-no-shell-escape` | pytest PASS | Fixed |
| BUG-007 | Files API could target SQLite path | Spring FileStorage | High | Broad data paths | Block non-resume `data/` | JUnit written | Fixed |
| BUG-008 | pypdf/urllib3/certifi/pyasn1 CVEs | Python deps | High | Outdated pins | Upgraded; pip-audit clean | pip-audit | Fixed |
| BUG-009 | setuptools CVE | Python | Medium | Outdated | ≥84.1.0 | pip-audit | Fixed |
| BUG-010 | react-router moderate CVEs | Frontend | Medium | v6 range | Upgrade to 7.18.5 | npm audit 0 | Fixed |
| BUG-011 | FastAPI on_event deprecation | Worker | Low | Framework API | Noted; behavior OK | Warning only | Open (low) |
| BUG-012 | Containers often root | Docker | Medium | Base images | Documented follow-up non-root | — | Open |
| BUG-013 | Full Compose E2E impossible this pass | Infra | Blocker for gate | Docker daemon down | User must start Docker Desktop | — | Open blocker |

No production secrets (live API keys) were found committed; `.env` / `.env.platform` gitignored.
