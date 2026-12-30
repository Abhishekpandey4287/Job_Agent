"""Cloud Chromium job discovery — Playwright connect to browser-worker.

Read-only. No Brave, no local CDP, no cookies. On CAPTCHA/login blocks,
record failure and continue other portals.
"""

from __future__ import annotations

import asyncio
from typing import Dict, List, Tuple

from job_agent.config import get_settings
from job_agent.discovery.base import JobSourceAdapter
from job_agent.discovery.brave_browser import DEFAULT_SEARCH_MATRIX
from job_agent.discovery.browser.brave_session import resolve_parallel_tabs
from job_agent.discovery.browser.cloud_session import (
    CloudBrowserSession,
    bind_page,
    cloud_browser_configured,
    unbind_page,
)
from job_agent.logging_config import get_logger
from job_agent.schemas import RawJob

logger = get_logger(__name__)


class CloudBrowserAdapter(JobSourceAdapter):
    """Discover jobs via Docker browser-worker (Playwright Chromium)."""

    name = "cloud_browser"
    MAX_CONSECUTIVE_EMPTY = 3

    def __init__(self):
        settings = get_settings()
        self.enabled = cloud_browser_configured()
        self.portals = [
            p
            for p in (
                settings.brave_portals_list
                or [
                    "indeed",
                    "glassdoor",
                    "wellfound",
                    "naukri",
                    "hirist",
                    "foundit",
                    "timesjobs",
                    "cutshort",
                    "instahyre",
                    "iimjobs",
                ]
            )
            if p.lower() not in ("linkedin", "shine")
        ]

    async def health_check(self) -> bool:
        return self.enabled

    async def search(self, query: str, location: str, max_results: int = 50) -> List[RawJob]:
        jobs, _, _, _ = await self.search_batch([(query, location)], max_per_combo=max_results)
        return jobs[:max_results]

    async def search_batch(
        self,
        search_matrix: List[tuple[str, str]] | None = None,
        max_per_combo: int = 50,
    ) -> Tuple[List[RawJob], List[str], Dict[str, int], Dict[str, str]]:
        if not self.enabled:
            return [], [], {}, {}

        matrix = search_matrix or DEFAULT_SEARCH_MATRIX
        all_jobs: List[RawJob] = []
        errors: List[str] = []
        blocked_portals: Dict[str, str] = {}
        portal_counts: Dict[str, int] = {}
        from job_agent.discovery.catalog import browser_extractors

        extractors = [e for e in browser_extractors() if e.name in self.portals]
        tab_count = resolve_parallel_tabs(
            int(getattr(get_settings(), "browser_parallel_tabs", 0) or 0),
            len(extractors),
        )

        try:
            async with CloudBrowserSession() as session:
                if tab_count:
                    print(f"  Cloud browser tabs: {tab_count} across {len(extractors)} sites")
                tabs = [await session.new_tab() for _ in range(tab_count)]
                tab_queue: asyncio.Queue = asyncio.Queue()
                for tab in tabs:
                    tab_queue.put_nowait(tab)

                async def _search_portal(extractor):
                    page = await tab_queue.get()
                    token = None
                    portal_jobs: List[RawJob] = []
                    portal_errors: List[str] = []
                    blocked_reason = ""
                    queries_run = 0
                    try:
                        token = bind_page(page)
                        consecutive_empty = 0
                        for query, location in matrix:
                            try:
                                jobs = await extractor.search(
                                    session, query, location, max_per_combo
                                )
                                queries_run += 1
                                if not jobs:
                                    consecutive_empty += 1
                                    blocker = await session.detect_blocker(wait_for_human=False)
                                    if blocker:
                                        blocked_reason = blocker
                                        logger.warning(
                                            "cloud_portal_blocked",
                                            portal=extractor.name,
                                            reason=blocker,
                                        )
                                        break
                                    if consecutive_empty >= self.MAX_CONSECUTIVE_EMPTY:
                                        blocked_reason = (
                                            f"0 jobs after {consecutive_empty} queries"
                                        )
                                        break
                                else:
                                    consecutive_empty = 0
                                portal_jobs.extend(jobs)
                            except Exception as e:
                                portal_errors.append(
                                    f"{extractor.name}/{query}/{location}: {e}"
                                )
                    finally:
                        if token is not None:
                            unbind_page(token)
                        tab_queue.put_nowait(page)
                    print(f"  [cloud:{extractor.name}] {len(portal_jobs)} jobs")
                    return extractor.name, portal_jobs, portal_errors, blocked_reason

                results = await asyncio.gather(
                    *[_search_portal(e) for e in extractors],
                    return_exceptions=True,
                )
                for result in results:
                    if isinstance(result, Exception):
                        errors.append(f"cloud_portal: {result}")
                        continue
                    name, portal_jobs, portal_errors, blocked_reason = result
                    portal_counts[name] = len(portal_jobs)
                    all_jobs.extend(portal_jobs)
                    errors.extend(portal_errors)
                    if blocked_reason:
                        blocked_portals[name] = blocked_reason
        except Exception as e:
            errors.append(f"cloud_session: {e}")
            logger.error("cloud_session_failed", error=str(e))

        return all_jobs, errors, portal_counts, blocked_portals
