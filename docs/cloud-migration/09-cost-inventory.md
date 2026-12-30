# Cost Inventory

Mandatory platform stack is **free/OSS** (Docker, React, Spring Boot, Python, Playwright, Chromium, PostgreSQL, SQLite).

## Zero mandatory cost components

| Component | Cost |
|-----------|------|
| Docker Compose services | $0 |
| Self-hosted Playwright Chromium | $0 |
| PostgreSQL container | $0 |
| SQLite file on volume | $0 |
| Local/bind volume storage | $0 (disk only) |

## Explicitly not introduced

Browserless, Browserbase, AWS S3, managed Redis, managed queues, paid object storage, paid monitoring SaaS.

## Optional integrations that **can** generate charges

Leave keys empty → sources stay disabled / skipped (must not crash discovery).

| Integration | Env vars | Notes |
|-------------|----------|-------|
| Adzuna | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Free tier available |
| JSearch (RapidAPI) | `RAPIDAPI_KEY` | Paid after free quota |
| SerpAPI | `SERPAPI_KEY` | Paid after free quota |
| Apify LinkedIn | `APIFY_API_TOKEN`, `APIFY_LINKEDIN_ENABLED` | Default **false** |
| Hunter.io | `HUNTER_API_KEY`, `HUNTER_ENABLED` | Free monthly credits; disable in cloud default |
| Gemini | `GEMINI_API_KEY` | Free tier limits |
| Groq | `GROQ_API_KEY` | Free/dev quotas |
| Cerebras | `CEREBRAS_API_KEY` | Trial/quotas |

## Free public sources (preferred when keys absent)

Remotive, Arbeitnow, RemoteOK, Himalayas, WeWorkRemotely RSS, Greenhouse/Lever/Ashby/SmartRecruiters public boards, DuckDuckGo web_search, cloud Chromium portals (may be CAPTCHA-blocked).

## Cloud `.env.platform` defaults

Paid/optional keys empty; `APIFY_LINKEDIN_ENABLED=false`; `HUNTER_ENABLED=false` recommended until you intentionally enable them.
