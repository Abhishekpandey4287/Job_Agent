#!/usr/bin/env bash
set -euo pipefail
PORT="${PLAYWRIGHT_PORT:-3000}"
echo "Starting Playwright browser server on 0.0.0.0:${PORT}"
exec npx --yes playwright@1.49.1 run-server --host 0.0.0.0 --port "${PORT}"
