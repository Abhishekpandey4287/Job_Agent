# QA / VAPT Strategy

**Date:** 2026-11-05  
**Scope:** Cloud Job Agent platform (React, Spring Boot, Python worker, Playwright browser-worker, Postgres, SQLite, Compose)

## Principles

- Prefer real execution over mocks for platform boundaries.
- Never change scoring/Excel/SQLite schema to “make tests green.”
- Isolated temp dirs for upload/path tests; do not mutate live profile masters.
- No offensive testing against third-party job portals.
- Docker daemon was **unavailable** during this pass → full Compose E2E marked SKIPPED with blockers listed in `10-final-release-readiness.md`.

## Layers tested

| Layer | Method |
|-------|--------|
| Python worker API | FastAPI TestClient + allowlist/path/TeX tests |
| Existing agents | Existing pytest suite (matching, excel, etc.) regression |
| File/path security | Unit tests + code review remediation |
| Auth/JWT design | Static review + rate-limit/startup secret validators |
| Dependencies | `pip-audit`, `npm audit` (executed) |
| Docker | Compose/Dockerfile static audit (no Trivy — daemon down) |
| Spring Boot | Code review + JUnit `FileStorageServiceTest` (compile via Maven image when Docker available) |

## Agent entry points under test

`full_pipeline`, `discovery`, `resume`, `referral` via allowlist only (`product_java` removed).
