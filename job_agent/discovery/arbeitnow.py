"""Arbeitnow public API for remote jobs."""

from datetime import datetime
from typing import List

import httpx

from job_agent.config import get_settings
from job_agent.discovery.base import JobSourceAdapter
from job_agent.discovery.india_eligibility import (
    is_india_location,
    should_keep_for_india_candidate,
)
from job_agent.discovery.keywords import matches_role_query
from job_agent.schemas import DateVerification, RawJob

class ArbeitnowAdapter(JobSourceAdapter):
    name = "arbeitnow"
    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"
    _cache: list | None = None

    def __init__(self):
        settings = get_settings()
        self.enabled = settings.arbeitnow_enabled

    async def health_check(self) -> bool:
        return self.enabled

    async def _fetch_all(self) -> list:
        if ArbeitnowAdapter._cache is not None:
            return ArbeitnowAdapter._cache
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(self.BASE_URL)
            resp.raise_for_status()
            ArbeitnowAdapter._cache = resp.json().get("data", [])
        return ArbeitnowAdapter._cache

    async def search(self, query: str, location: str, max_results: int = 50) -> List[RawJob]:
        if not self.enabled:
            return []

        all_data = await self._fetch_all()
        jobs: List[RawJob] = []
        for item in all_data:
            title = item.get("title", "")
            tags = " ".join(item.get("tags", []) or [])
            description = item.get("description", "") or ""
            combined = f"{title} {tags}".lower()

            if query and query != "*" and not matches_role_query(combined, query):
                continue

            remote = bool(item.get("remote", False))
            # Tags often carry \"Remote\" while location is a European city.
            if not remote and "remote" in tags.lower():
                remote = True

            # Never inherit the search-location argument — empty API location is unknown.
            api_location = (item.get("location") or "").strip()
            if api_location:
                job_location = api_location
            elif remote:
                job_location = "Remote"
            else:
                # On-site role with no location → not usable for India targeting.
                continue

            if not should_keep_for_india_candidate(
                location=job_location,
                description=description,
                title=title,
                tags=tags,
                is_remote=remote,
            ):
                continue

            posted = None
            verified = DateVerification.UNKNOWN
            if item.get("created_at"):
                try:
                    posted = datetime.utcfromtimestamp(item["created_at"])
                    verified = DateVerification.VERIFIED
                except (ValueError, TypeError, OSError):
                    pass

            slug = item.get("slug", "")
            url = item.get("url") or (f"https://www.arbeitnow.com/jobs/{slug}" if slug else "")

            jobs.append(RawJob(
                source=self.name,
                source_job_id=slug,
                title=title,
                company=item.get("company_name", "Unknown"),
                location=job_location or ("Remote" if remote else location),
                description=description,
                job_url=url,
                application_url=url,
                date_posted=posted,
                date_posted_verified=verified,
                is_remote=remote or is_india_location(job_location, description),
                remote_india_eligible=True,
                raw_data=item,
            ))

            if len(jobs) >= max_results:
                break

        return jobs
