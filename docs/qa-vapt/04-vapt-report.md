# VAPT Report

**Classification:** Private single-user platform  
**Rules of engagement:** Own stack only; no attacks on third-party job sites.

## Executive summary

Critical/high issues found in review were **remediated in code** and covered by regression tests where practical. Full dynamic penetration against a running Compose stack was **not completed** because Docker Desktop was not running.

## OWASP Top 10 mapping

| OWASP | Assessment | Status |
|-------|------------|--------|
| A01 Broken Access Control | JWT on APIs; worker token; no public registration | Improved; E2E pending Docker |
| A02 Cryptographic Failures | BCrypt passwords; HMAC JWT; weak-default detector | Fixed + warn/enforce |
| A03 Injection | Allowlist agents; parameterized SQL; TeX shell blocked | Fixed + tests |
| A04 Insecure Design | SQLite sole writer; internal worker | OK by design |
| A05 Misconfiguration | Internal ports unpublished; CORS tightened | Fixed |
| A06 Vulnerable Components | pip-audit + npm audit run; upgraded | Clean after upgrades |
| A07 Auth Failures | Rate limit; missing creds → 400 | Fixed |
| A08 Integrity | No arbitrary upload exec; TeX no-shell-escape | Fixed |
| A09 Logging/Monitoring | Execution logs; warn on weak secrets | Partial |
| A10 SSRF | No user URL proxy in Spring files | Low residual on agent HTTP clients |

## Detailed findings

### VAPT-001 — Default development secrets
- **Severity:** High (Critical if exposed to internet with defaults)
- **Evidence:** `.env.platform` shipped with a placeholder admin password / weak JWT
- **Remediation:** Startup validator + docs; set `ENFORCE_STRONG_SECRETS=true` for production
- **Retest:** Code present; runtime enforce when flag set
- **Status:** Mitigated (config discipline required)

### VAPT-002 — Login brute force
- **Severity:** High
- **Remediation:** In-memory rate limiter
- **Status:** Fixed

### VAPT-003 — Path traversal / TeX command execution
- **Severity:** High
- **Remediation:** Allowlist roots, filename sanitize, TeX deny-list, `-no-shell-escape`
- **Retest:** `tests/test_security_files.py` PASS
- **Status:** Fixed

### VAPT-004 — Command injection via agent start
- **Severity:** Critical (if missing allowlist)
- **Evidence:** Unknown agentId returns 400 in TestClient
- **Status:** Fixed / verified

### VAPT-005 — CORS misconfiguration
- **Severity:** High
- **Status:** Fixed

### VAPT-006 — Dependency CVEs (pypdf, urllib3, certifi, pyasn1, setuptools, react-router)
- **Severity:** High/Medium
- **Remediation:** Upgraded; `pip-audit` clean; `npm audit` 0 vulns
- **Status:** Fixed

## Out of scope / not exploited

- CAPTCHA bypass on job portals
- LinkedIn automation
- Cloud metadata SSRF via discovery HTTP clients (existing agent code; residual risk documented)
