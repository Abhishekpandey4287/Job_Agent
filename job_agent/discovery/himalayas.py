"""Himalayas remote jobs public API adapter."""

from __future__ import annotations

from datetime import datetime
from typing import List

import httpx

from job_agent.config import get_settings
from job_agent.discovery.base import JobSourceAdapter
from job_agent.discovery.india_eligibility import (
    location_restrictions_include_india,
    should_keep_for_india_candidate,
)
from job_agent.logging_config import get_logger
from job_agent.schemas import DateVerification, RawJob

logger = get_logger(__name__)

API_URL = "https://himalayas.app/jobs/api"


class HimalayasAdapter(JobSourceAdapter):
    name = "himalayas"

    def __init__(self):
        settings = get_settings()
        self.enabled = bool(getattr(settings, "enable_himalayas", True))

    async def health_check(self) -> bool:
        return self.enabled

    async def search(self, query: str, location: str, max_results: int = 50) -> List[RawJob]:
        if not self.enabled:
            return []
        jobs: List[RawJob] = []
        headers = {"User-Agent": "job-search-agent/1.0 (personal job search)"}
        # Page until we fill max_results — recent rows are mostly US-restricted.
        page_limit = 100
        max_pages = 20
        q_tokens = [
            t for t in (query or "").lower().replace("-", " ").split()
            if len(t) > 2 and t != "*"
        ]

        try:
            async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
                cursor = None
                for _ in range(max_pages):
                    params: dict = {"limit": page_limit}
                    if cursor:
                        params["cursor"] = cursor
                    resp = await client.get(API_URL, params=params)
                    if resp.status_code != 200:
                        logger.warning("himalayas_http", status=resp.status_code)
                        break
                    data = resp.json()
                    batch = data.get("jobs") if isinstance(data, dict) else data
                    if not isinstance(batch, list) or not batch:
                        break
                    _consume_himalayas_batch(batch, q_tokens, jobs, max_results)
                    if len(jobs) >= max_results:
                        break
                    cursor = data.get("nextCursor") if isinstance(data, dict) else None
                    if not cursor:
                        break
        except Exception as e:
            logger.error("himalayas_failed", error=str(e))
            return []

        return jobs


def _consume_himalayas_batch(
    rows: list,
    q_tokens: list[str],
    jobs: List[RawJob],
    max_results: int,
) -> None:
    for item in rows:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        company = str(
            (item.get("companyName") or item.get("company") or "")
            if not isinstance(item.get("company"), dict)
            else item.get("company", {}).get("name", "")
        )
        if not title:
            continue

        restrictions = item.get("locationRestrictions")
        if isinstance(restrictions, str):
            restrictions = [restrictions]
        if not isinstance(restrictions, list):
            restrictions = []

        categories = " ".join(
            str(c) for c in (item.get("categories") or item.get("parentCategories") or [])
        )
        excerpt = str(item.get("excerpt") or "")
        description = str(item.get("description") or excerpt or "")
        blob = f"{title} {excerpt} {categories}".lower()
        if q_tokens and not any(t in blob or t in description.lower()[:2000] for t in q_tokens):
            continue

        if not should_keep_for_india_candidate(
            location="Remote",
            description=description,
            title=title,
            is_remote=True,
            location_restrictions=restrictions,
        ):
            continue

        india_ok = location_restrictions_include_india(restrictions)
        loc_label = "Remote - India" if india_ok and restrictions else "Remote - Worldwide"
        if restrictions:
            if len(restrictions) == 1:
                loc_label = f"Remote - {restrictions[0]}"
            elif india_ok:
                loc_label = "Remote - India (+ other countries)"

        url = str(item.get("applicationLink") or item.get("url") or item.get("guid") or "")
        job_id = str(item.get("id") or item.get("slug") or url)
        posted = None
        for key in ("pubDate", "publishedDate", "createdAt"):
            raw = item.get(key)
            if not raw:
                continue
            try:
                if isinstance(raw, (int, float)):
                    posted = datetime.utcfromtimestamp(int(raw))
                else:
                    posted = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
                break
            except Exception:
                pass

        jobs.append(
            RawJob(
                source="himalayas",
                source_job_id=job_id,
                title=title,
                company=company or "Unknown",
                location=loc_label,
                description=description[:8000],
                job_url=url,
                application_url=url,
                date_posted=posted,
                date_posted_verified=DateVerification.ESTIMATED if posted else DateVerification.UNKNOWN,
                is_remote=True,
                remote_india_eligible=True,
                raw_data=item,
            )
        )
        if len(jobs) >= max_results:
            return
