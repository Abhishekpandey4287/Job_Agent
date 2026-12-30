"""Greenhouse job board API — company career pages."""

from datetime import datetime
from typing import List

import httpx

from job_agent.discovery.boards_loader import greenhouse_boards
from job_agent.discovery.base import JobSourceAdapter
from job_agent.discovery.india_eligibility import (
    greenhouse_is_remote,
    greenhouse_office_requirement,
    is_india_location,
    location_looks_non_india,
    should_keep_for_india_candidate,
)
from job_agent.discovery.keywords import matches_track
from job_agent.schemas import DateVerification, RawJob


def _location_name(item: dict) -> str:
    locs = item.get("location", {})
    if isinstance(locs, dict):
        return str(locs.get("name") or "")
    if isinstance(locs, str):
        return locs
    return ""


def _passes_geo_prefilter(loc_name: str, is_remote: bool) -> bool:
    """Cheap list-endpoint gate before fetching full JD HTML."""
    if is_india_location(loc_name):
        return True
    if not is_remote:
        return False
    # Remote + explicit non-India location (Remote US, London, …) → drop early.
    if location_looks_non_india(loc_name):
        return False
    # Ambiguous \"Remote\" — keep for description inspection.
    return True


class GreenhouseAdapter(JobSourceAdapter):
    name = "greenhouse"

    async def health_check(self) -> bool:
        return len(greenhouse_boards()) > 0

    async def search(self, query: str, location: str, max_results: int = 50) -> List[RawJob]:
        boards = greenhouse_boards()
        if not boards:
            return []

        # Fair share so early boards don't starve the rest of the list.
        per_board = max(3, max_results // max(len(boards), 1))
        jobs: List[RawJob] = []

        async with httpx.AsyncClient(timeout=25.0) as client:
            for board in boards:
                board_hits = 0
                list_url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
                try:
                    resp = await client.get(list_url)
                    if resp.status_code != 200:
                        continue
                    data = resp.json()
                except httpx.HTTPError:
                    continue

                for item in data.get("jobs", []):
                    if board_hits >= per_board:
                        break

                    title = item.get("title", "") or ""
                    loc_name = _location_name(item)
                    metadata = item.get("metadata") if isinstance(item.get("metadata"), list) else []
                    office_req = greenhouse_office_requirement(metadata)
                    is_remote = greenhouse_is_remote(loc_name, metadata)

                    if not _passes_geo_prefilter(loc_name, is_remote):
                        continue

                    job_id = item.get("id", "")
                    absolute_url = item.get("absolute_url", "")
                    description = ""
                    published = item.get("first_published")
                    posted = None
                    verified = DateVerification.UNKNOWN

                    try:
                        detail = await client.get(
                            f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}"
                        )
                        if detail.status_code == 200:
                            d = detail.json()
                            description = str(d.get("content") or "")[:8000]
                            published = d.get("first_published") or published
                            if isinstance(d.get("metadata"), list) and d["metadata"]:
                                metadata = d["metadata"]
                                office_req = greenhouse_office_requirement(metadata)
                                is_remote = greenhouse_is_remote(loc_name, metadata)
                            if d.get("company_name"):
                                item = {**item, "company_name": d["company_name"]}
                    except httpx.HTTPError:
                        pass

                    if published:
                        try:
                            posted = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
                            verified = DateVerification.VERIFIED
                        except ValueError:
                            pass
                    india_based = is_india_location(loc_name, description)
                    if not should_keep_for_india_candidate(
                        location=loc_name,
                        description=description,
                        title=title,
                        is_remote=is_remote,
                    ):
                        continue

                    if query not in ("", "*"):
                        if not matches_track(title, description, query):
                            # India-based roles still pass a generic engineering track check.
                            if not (india_based and matches_track(title, description, "")):
                                continue

                    company = item.get("company_name") or board.replace("-", " ").title()
                    display_location = loc_name or location
                    if office_req and office_req.lower() not in (display_location or "").lower():
                        display_location = f"{display_location} ({office_req})".strip()

                    india_eligible = india_based or (
                        is_remote
                        and should_keep_for_india_candidate(
                            location=loc_name,
                            description=description,
                            title=title,
                            is_remote=True,
                        )
                    )

                    jobs.append(RawJob(
                        source=f"greenhouse:{board}",
                        source_job_id=str(job_id),
                        title=title,
                        company=str(company),
                        location=display_location,
                        description=description,
                        job_url=absolute_url,
                        application_url=absolute_url,
                        date_posted=posted,
                        date_posted_verified=verified,
                        is_remote=is_remote,
                        remote_india_eligible=bool(india_eligible),
                        raw_data={**item, "office_requirement": office_req},
                    ))
                    board_hits += 1

        return jobs[:max_results]
