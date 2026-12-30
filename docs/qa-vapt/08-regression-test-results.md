# Regression — Existing Python Agents

## Goal

Cloud wrap must not change scoring, Excel dual-track headers, or SQLite schema.

## Executed

| Suite | Result |
|-------|--------|
| `tests/test_matching.py` | PASS (with existing skips) |
| `tests/test_job_ids.py` (earlier session) | PASS |
| `tests/test_security_files.py` | PASS — does not alter scoring |
| Allowlist argv for morning path | PASS — exact `--with-resume --skip-referral` |

## Expected cloud vs local Brave differences (documented, not “fixed”)

| Source class | Local Brave Switch | Cloud Chromium |
|--------------|--------------------|----------------|
| API/ATS/Serp/web | Same | Same |
| Public portals | Better with cookies | CAPTCHA/login may empty |
| Naukri/Instahyre/etc. | Often works logged-in | Frequently blocked — log & continue |

Do **not** retune match weights to compensate for fewer portal jobs.

## Local Mac path

Brave scripts and `BRAVE_*` env remain for offline use when `CLOUD_BROWSER_ENABLED=false`.

## Compose E2E vs local Excel parity

SKIPPED — requires Docker + a discovery run. After first cloud run, compare:

- Column headers of `android_backend_jobs_*.xlsx`
- Score distribution for overlapping job URLs
- Presence of `top_matches.json`
