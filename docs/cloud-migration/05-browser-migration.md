# Phase 5 — Browser Migration

## Goal

Remove local Brave/CDP dependency from the **cloud** execution path while keeping Mac Brave available for local offline runs.

## Cloud protocol

Browser worker runs Playwright server:

```bash
npx playwright@1.49.1 run-server --host 0.0.0.0 --port 3000
```

Python connects with the official Playwright API:

```python
browser = await playwright.chromium.connect(BROWSER_WS_ENDPOINT)
# e.g. ws://browser-worker:3000/
```

Implemented in `job_agent/discovery/browser/cloud_session.py` and used by:

- `job_agent/discovery/cloud_browser.py` (portal discovery)
- `job_agent/discovery/browser/jd_enricher.py` (when `CLOUD_BROWSER_ENABLED` + endpoint set)
- `job_agent/discovery/catalog.py` `_collect_browser` (cloud preferred)

## Cloud compose env

```
CLOUD_BROWSER_ENABLED=true
BRAVE_BROWSER_ENABLED=false
BROWSER_WS_ENDPOINT=ws://browser-worker:3000/
```

## Explicitly not used in cloud

- `scripts/start_brave_debug.sh`
- Port 9222 / local CDP
- Brave Switch profile / cookies
- Frontend browser automation

## Failure policy

CAPTCHA / login / anti-bot → record blocked reason → continue other sources. No bypass.

## Local Mac

Unset cloud flags (or leave defaults): Brave CDP path in `BraveBrowserAdapter` remains intact.
