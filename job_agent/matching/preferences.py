"""Hard preference filters: salary floor, excluded companies, employment types."""

from __future__ import annotations

import re
from typing import Iterable, Sequence

from job_agent.config import Settings
from job_agent.logging_config import get_logger
from job_agent.schemas import EmploymentType, NormalizedJob, SeniorityLevel

logger = get_logger(__name__)

_SALARY_NUM = re.compile(r"(\d+(?:[.,]\d+)?)\s*([lLkK]|lac|lakh|cr|crore)?")


def _parse_salary_lpa(text: str) -> float | None:
    """Best-effort annual LPA (lakhs) from free-text salary."""
    raw = (text or "").lower().replace(",", "")
    if not raw.strip():
        return None
    # ₹12-18 LPA / 12 LPA / 15L
    matches = _SALARY_NUM.findall(raw)
    if not matches:
        return None
    values: list[float] = []
    for num, unit in matches:
        try:
            n = float(num.replace(",", ""))
        except ValueError:
            continue
        u = (unit or "").lower()
        if u in ("cr", "crore"):
            n *= 100
        elif u in ("k",) and "lpa" not in raw and "lac" not in raw:
            # 1500k INR ≈ treat as absolute thousands → /100 for LPA rough
            n = n / 100.0
        values.append(n)
    if not values:
        return None
    return max(values)


def company_excluded(company: str, excluded: Sequence[str]) -> bool:
    name = (company or "").strip().lower()
    if not name:
        return False
    for item in excluded:
        needle = (item or "").strip().lower()
        if needle and needle in name:
            return True
    return False


def passes_preferences(job: NormalizedJob, settings: Settings) -> tuple[bool, str]:
    excluded = [
        c.strip()
        for c in (settings.excluded_companies or "").split(",")
        if c.strip()
    ]
    if company_excluded(job.company, excluded):
        return False, f"excluded_company:{job.company}"

    allowed_types = [
        t.strip().upper().replace("-", "_").replace(" ", "_")
        for t in (settings.allowed_employment_types or "").split(",")
        if t.strip()
    ]
    if allowed_types and job.employment_type != EmploymentType.UNKNOWN:
        et = job.employment_type.name.upper()
        ev = job.employment_type.value.upper().replace("-", "_").replace(" ", "_")
        if et not in allowed_types and ev not in allowed_types:
            return False, f"employment_type:{job.employment_type.value}"

    blocked_seniority = [
        s.strip().upper().replace("-", "_").replace(" ", "_")
        for s in (settings.blocked_seniority or "").split(",")
        if s.strip()
    ]
    if blocked_seniority and job.seniority != SeniorityLevel.UNKNOWN:
        sn = job.seniority.name.upper()
        sv = job.seniority.value.upper().replace("-", "_").replace(" ", "_")
        if sn in blocked_seniority or sv in blocked_seniority:
            return False, f"blocked_seniority:{job.seniority.value}"

    min_lpa = float(getattr(settings, "min_salary_lpa", 0) or 0)
    if min_lpa > 0 and job.salary:
        parsed = _parse_salary_lpa(job.salary)
        if parsed is not None and parsed < min_lpa:
            return False, f"salary_below_min:{parsed}<{min_lpa}"

    return True, ""


def filter_by_preferences(
    jobs: Iterable[NormalizedJob],
    settings: Settings,
) -> list[NormalizedJob]:
    kept: list[NormalizedJob] = []
    dropped = 0
    for job in jobs:
        ok, reason = passes_preferences(job, settings)
        if ok:
            kept.append(job)
        else:
            dropped += 1
            logger.info(
                "preference_filtered",
                company=job.company,
                title=job.title,
                reason=reason,
            )
    if dropped:
        logger.info("preference_filter_complete", kept=len(kept), dropped=dropped)
    return kept
