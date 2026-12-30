"""Job posting freshness classification and filtering.

Freshness is established only from real timestamps. An undated job is
``unknown`` — never treated as fresh just to fill a report.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import List, Sequence

from job_agent.schemas import DateVerification, NormalizedJob


class FreshnessBucket(str, Enum):
    H0_24 = "0-24h"
    H24_48 = "24-48h"
    OLD = ">48h"
    UNKNOWN = "unknown"


def _as_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def classify_freshness(
    date_posted: datetime | None,
    *,
    now: datetime | None = None,
) -> FreshnessBucket:
    """Map a posting timestamp into a freshness bucket."""
    if date_posted is None:
        return FreshnessBucket.UNKNOWN
    now = _as_naive_utc(now or datetime.utcnow())
    posted = _as_naive_utc(date_posted)
    age = now - posted
    if age < timedelta(0):
        # Clock skew / future dates — treat as brand new.
        return FreshnessBucket.H0_24
    if age <= timedelta(hours=24):
        return FreshnessBucket.H0_24
    if age <= timedelta(hours=48):
        return FreshnessBucket.H24_48
    return FreshnessBucket.OLD


def is_fresh_enough(
    job: NormalizedJob,
    *,
    max_age_hours: float = 48.0,
    allow_unknown: bool = False,
    now: datetime | None = None,
) -> bool:
    """True when the job has a known date within ``max_age_hours``.

    Unknown dates are rejected by default — inventing freshness is worse than
    exporting fewer than 40 rows.
    """
    if job.date_posted is None:
        return allow_unknown
    age = _as_naive_utc(now or datetime.utcnow()) - _as_naive_utc(job.date_posted)
    return timedelta(0) <= age <= timedelta(hours=max_age_hours)


def filter_fresh_jobs(
    jobs: Sequence[NormalizedJob],
    *,
    max_age_hours: float = 48.0,
    allow_unknown: bool = False,
    now: datetime | None = None,
) -> List[NormalizedJob]:
    return [
        j for j in jobs
        if is_fresh_enough(
            j, max_age_hours=max_age_hours, allow_unknown=allow_unknown, now=now
        )
    ]


def parse_relative_date(text: str) -> tuple[datetime | None, DateVerification]:
    """Estimate posting time from a portal's relative age label."""
    text = text.lower().strip()
    now = datetime.utcnow()
    match = re.search(r"\b(\d+)\s*(minute|hour|day)s?\b", text)
    if match:
        delta = timedelta(**{match[2] + "s": int(match[1])})
        return now - delta, DateVerification.ESTIMATED
    if "just now" in text or "today" in text:
        return now, DateVerification.ESTIMATED
    if "yesterday" in text:
        return now - timedelta(days=1), DateVerification.ESTIMATED
    return None, DateVerification.UNKNOWN
