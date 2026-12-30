# Dependency Scan Results

**Executed:** 2026-11-05

## Python (`pip-audit`)

### Before remediation
- certifi 2026.7.22 — PYSEC-2026-4320
- urllib3 2.7.0 — multiple PYSEC
- pyasn1 0.6.4 — CVE-2026-11919x
- pypdf 6.16.2 — many CVE/PYSEC (upgrade to ≥6.21.4)
- setuptools 82.0.0 — PYSEC/GHSA (upgrade to ≥84.1.0)

### After remediation
```
No known vulnerabilities found
```
(Local package `job-search-agent` skipped as non-PyPI — expected)

Pinned floor: `pypdf>=6.21.4` in `pyproject.toml`.

## React (`npm audit` in `platform/frontend`)

### Before
- react-router / react-router-dom — 2 moderate (GHSA open redirect / constructor injection)

### After
- Upgraded to `react-router-dom@7.18.5`
- `npm audit` → **found 0 vulnerabilities**

## Spring Boot / Docker images

- OWASP Dependency-Check / Trivy: **not run** (Maven not installed locally; Docker daemon down)
- Plan: run inside CI or `docker run aquasec/trivy` once Docker is available

## Residual risk

Transitive CVEs may reappear; re-run `pip-audit` and `npm audit` before each release.
