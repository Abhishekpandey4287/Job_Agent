# Functional Test Results

## Automated (executed)

| Area | Result | Evidence |
|------|--------|----------|
| Worker allowlist | PASS | `tests/test_job_platform_allowlist.py` |
| Worker auth / injection boundary | PASS | `tests/test_worker_api_security.py` (15 security+allowlist tests green with matching) |
| Path traversal / TeX deny | PASS | `tests/test_security_files.py` |
| Matching regression | PASS | `tests/test_matching.py` (unchanged scores) |
| LaTeX `-no-shell-escape` present | PASS | `latex_generator.py` line ~507 |

## Manual / Compose (blocked — Docker daemon down)

| Area | Result | Notes |
|------|--------|-------|
| Login UI | SKIPPED | Requires `docker compose up` |
| Dashboard live stats | SKIPPED | |
| Start discovery/resume/referral | SKIPPED | |
| File browser download | SKIPPED | |
| 07:45 schedule fire | SKIPPED | Validated by code inspection: `MorningScheduler` cron `0 45 7 * * *` Asia/Kolkata → `full_pipeline` |
| Persistence after recreate | SKIPPED | Bind mounts designed; not runtime-verified this pass |

## Code-verified functional contracts

- Morning path argv: `scripts/run_full_search.py --with-resume --skip-referral`
- Referral independent agent id `referral`
- SQLite reads only via worker; Spring has no SQLite writer
- Dashboard uses worker `/dashboard/counts` (no hardcoded prod stats in React)

## Retest after fixes

Security + allowlist + matching: **15 passed, 3 skipped** (matching skips unrelated).
