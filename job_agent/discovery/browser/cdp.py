"""Find the configured browser or a local Brave debugging session."""

import asyncio

import httpx

from job_agent.config import get_settings


async def detect_cdp() -> str:
    configured = get_settings().brave_cdp_url.rstrip("/")
    async with httpx.AsyncClient(timeout=2.0, trust_env=False) as client:

        async def available(url: str) -> bool:
            try:
                response = await client.get(f"{url}/json/version")
                return response.status_code == 200
            except (httpx.HTTPError, httpx.InvalidURL):
                return False

        if configured and await available(configured):
            return configured

        urls = [f"http://127.0.0.1:{port}" for port in range(9222, 9231)]
        urls = [url for url in urls if url != configured]
        results = await asyncio.gather(*(available(url) for url in urls))
        return next((url for url, ok in zip(urls, results) if ok), "")
