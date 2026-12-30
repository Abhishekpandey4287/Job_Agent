"""Cloud Playwright session via remote browser-worker.

Uses the official Playwright connection protocol:

    browser = await playwright.chromium.connect(BROWSER_WS_ENDPOINT)

No local Brave, no local CDP port 9222, no local profiles or cookies.
"""

from __future__ import annotations

import asyncio
import contextvars
from typing import Optional

from job_agent.config import get_settings
from job_agent.logging_config import get_logger

logger = get_logger(__name__)

_active_page: contextvars.ContextVar = contextvars.ContextVar(
    "cloud_browser_active_page", default=None
)


def bind_page(page):
    return _active_page.set(page)


def unbind_page(token) -> None:
    _active_page.reset(token)


def current_page(fallback):
    bound = _active_page.get()
    return fallback if bound is None else bound


class CloudBrowserSession:
    """Read-only Playwright session against the Docker browser-worker."""

    def __init__(self, ws_endpoint: str | None = None):
        settings = get_settings()
        self.ws_endpoint = (ws_endpoint or settings.browser_ws_endpoint or "").strip()
        self.captcha_wait_seconds = 0  # no human solve in cloud
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._owned_pages: list = []

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, *args):
        await self.close()

    async def connect(self):
        if not self.ws_endpoint:
            raise RuntimeError(
                "BROWSER_WS_ENDPOINT is not set. Cloud browser requires the browser-worker."
            )
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.connect(self.ws_endpoint)
        self._context = await self._browser.new_context(
            viewport={"width": 1440, "height": 900},
            ignore_https_errors=True,
        )
        self._page = await self._context.new_page()
        logger.info("cloud_browser_connected", endpoint=self.ws_endpoint)

    @property
    def page(self):
        page = current_page(self._page)
        if not page:
            raise RuntimeError("Cloud browser session not connected")
        return page

    async def new_tab(self):
        if not self._context:
            raise RuntimeError("Cloud browser session not connected")
        page = await self._context.new_page()
        self._owned_pages.append(page)
        return page

    async def navigate(self, url: str, wait_ms: int = 3000):
        page = self.page
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await asyncio.sleep(wait_ms / 1000)
        except Exception as e:
            logger.warning("cloud_navigation_failed", url=url, error=str(e))
            raise

    async def detect_blocker(self, *, wait_for_human: bool = False) -> Optional[str]:
        """Detect CAPTCHA / auth walls. Never bypass. Cloud never waits for humans."""
        del wait_for_human
        page = self.page
        url = (page.url or "").lower()
        url_blockers = [
            ("/authwall", "Authentication wall"),
            ("cdn-cgi/challenge", "Security challenge detected"),
            ("/challenge-platform/", "Security challenge detected"),
            ("accounts.google.com/v3/signin", "Login required"),
            ("/login", "Login required"),
            ("/signin", "Login required"),
        ]
        for signal, reason in url_blockers:
            if signal in url:
                return reason
        try:
            reason = await page.evaluate(
                """() => {
                  const title = (document.title || '').toLowerCase();
                  const text = ((document.body && document.body.innerText) || '')
                    .slice(0, 4000).toLowerCase();
                  if (title.includes('captcha') || title.includes('attention required'))
                    return 'CAPTCHA / challenge page';
                  if (text.includes('verify you are human') || text.includes('unusual traffic'))
                    return 'Bot protection / CAPTCHA';
                  if (text.includes('please sign in') || text.includes('log in to continue'))
                    return 'Login required';
                  return null;
                }"""
            )
            return reason
        except Exception:
            return None

    async def close(self):
        for page in self._owned_pages:
            try:
                await page.close()
            except Exception:
                pass
        self._owned_pages.clear()
        if self._context:
            try:
                await self._context.close()
            except Exception:
                pass
        if self._browser:
            try:
                await self._browser.close()
            except Exception:
                pass
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception:
                pass
        self._context = None
        self._browser = None
        self._playwright = None
        self._page = None
        logger.info("cloud_browser_closed")


def cloud_browser_configured() -> bool:
    settings = get_settings()
    return bool(
        getattr(settings, "cloud_browser_enabled", False)
        and (getattr(settings, "browser_ws_endpoint", "") or "").strip()
    )
