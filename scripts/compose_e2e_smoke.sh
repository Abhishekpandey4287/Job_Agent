#!/usr/bin/env bash
# Compose smoke gate — run after Docker Desktop is up.
# Usage:
#   cp .env.platform.example .env.platform   # rotate secrets for real deploys
#   ./scripts/compose_e2e_smoke.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
ENV_FILE="${ENV_FILE:-.env.platform}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE — copy from .env.platform.example first"
  exit 1
fi

# shellcheck disable=SC1090
set -a
# shellcheck source=/dev/null
source "$ENV_FILE"
set +a

if [[ "${ENFORCE_STRONG_SECRETS:-false}" == "true" ]]; then
  weak=0
  for var in JWT_SECRET WORKER_SHARED_SECRET ADMIN_PASSWORD POSTGRES_PASSWORD; do
    val="${!var:-}"
    case "$val" in
      ""|*change-me*|*changeme*|*change_me*|dev-worker*|secret|password|changeme)
        echo "FAIL: $var looks weak while ENFORCE_STRONG_SECRETS=true"
        weak=1
        ;;
    esac
  done
  if [[ "$weak" -ne 0 ]]; then
    exit 1
  fi
  echo "OK: strong-secrets check passed"
else
  echo "WARN: ENFORCE_STRONG_SECRETS is not true — fine for localhost only"
fi

if ! docker info >/dev/null 2>&1; then
  echo "FAIL: Docker daemon not available"
  exit 1
fi

echo "Building and starting Compose stack..."
docker compose --env-file "$ENV_FILE" up --build -d

cleanup() {
  docker compose --env-file "$ENV_FILE" ps
}
trap cleanup EXIT

echo "Waiting for backend health..."
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${BACKEND_PORT:-8080}/api/health" >/dev/null 2>&1; then
    echo "OK: /api/health"
    break
  fi
  if [[ "$i" -eq 60 ]]; then
    echo "FAIL: backend health timeout"
    docker compose --env-file "$ENV_FILE" logs --tail=80 backend python-worker || true
    exit 1
  fi
  sleep 2
done

HEALTH="$(curl -fsS "http://127.0.0.1:${BACKEND_PORT:-8080}/api/health")"
echo "$HEALTH" | grep -qi '"status"\|UP\|ok' || {
  echo "FAIL: unexpected health payload: $HEALTH"
  exit 1
}

echo "Smoke checks passed. Finish full checklist in docs/cloud-migration/08-e2e-checklist.md"
echo "UI: http://127.0.0.1:${FRONTEND_PORT:-5174}"
