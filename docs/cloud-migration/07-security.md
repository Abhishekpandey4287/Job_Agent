# Phase 8 — Security

## Authentication

- JWT Bearer tokens issued by Spring Boot (`/api/auth/login`)
- Passwords hashed with BCrypt
- Single seeded admin user (`ADMIN_USERNAME` / `ADMIN_PASSWORD`)
- `ROLE_ADMIN` stub for future multi-user

## Authorization

- All `/api/**` except `/api/health` and `/api/auth/login` require JWT
- Python worker requires `X-Worker-Token` shared secret (not exposed to browsers)

## Command injection protection

- Worker allowlists agent IDs only
- No arbitrary shell from frontend or Spring

## File safety

- Downloads/uploads restricted to `output/` and `data/resume/`
- Path traversal (`..`) rejected
- Upload type/size limits (JSON/TEX/PDF/XLSX/MD/TXT, 10MB)

## Secrets

- Never commit `.env` / `.env.platform`
- Do not expose API keys, JWT secret, worker secret, DB password in UI responses
- Optional chargeable API keys remain env-only

## Transport

- Local Compose: HTTP
- Production host: terminate HTTPS at reverse proxy (Caddy/nginx/Traefik) in front of `frontend`

## Audit

- PostgreSQL `audit_logs` table reserved; extend as needed for destructive profile ops
