"""Shared role/location matching for all discovery adapters."""

import re
from datetime import datetime, timedelta
from typing import Optional

ANDROID_KEYWORDS = [
    "android", "kotlin", "mobile developer", "mobile engineer",
    "mobile software", "jetpack", "android sdk",
]

BACKEND_KEYWORDS = [
    "backend", "java developer", "java engineer", "spring boot",
    "springboot", "microservices", "server-side", "api developer",
    "java backend", "software engineer - java", "software engineer - backend",
]

HYBRID_KEYWORDS = [
    "full stack mobile", "full-stack mobile", "android and backend",
    "mobile and backend", "kotlin and spring",
]

MUMBAI_LOCATIONS = ["mumbai", "navi mumbai", "thane", "mmr"]
INDIA_LOCATIONS = [
    "india", "bengaluru", "bangalore", "hyderabad", "pune", "delhi", "ncr",
    "noida", "gurgaon", "gurugram", "chennai", "kolkata", "ahmedabad",
    "remote india", "india remote",
]

def matches_role_query(text: str, query: str) -> bool:
    """Match focused terms, including short identifiers such as AI and ML."""
    tokens = re.findall(r"[a-z0-9+#]+", query.lower())
    terms = [t for t in tokens if t not in {"engineer", "developer", "software", "senior", "junior"}]
    return any(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", text.lower()) for t in terms or tokens)


def matches_track(title: str, description: str = "", query: str = "") -> bool:
    text = f"{title} {description} {query}".lower()
    all_kw = ANDROID_KEYWORDS + BACKEND_KEYWORDS + HYBRID_KEYWORDS
    if query:
        for w in query.lower().split():
            if len(w) > 2 and w in text:
                return True
    return any(k in text for k in all_kw)


def should_include_ats_job(
    title: str,
    description: str,
    loc_name: str,
    query: str,
    target_location: str,
) -> bool:
    """Broad ATS inclusion — filter relevance later in pipeline, not at fetch."""
    if matches_track(title, description, query):
        return True
    if matches_location(loc_name, description, target_location or "India"):
        return True
    return False


def matches_location(location: str, description: str, target: str) -> bool:
    from job_agent.discovery.india_eligibility import (
        is_india_location,
        remote_open_to_india,
    )

    combined = f"{location} {description}".lower().strip()
    target_l = target.lower()

    if not combined:
        return target_l in ("remote", "india", "")

    if any(m in combined for m in MUMBAI_LOCATIONS):
        return target_l in ("mumbai", "navi mumbai", "thane", "mumbai metropolitan region", "remote", "india", "")
    if any(i in combined for i in INDIA_LOCATIONS) or is_india_location(location, description):
        return True
    if "remote" in combined:
        return remote_open_to_india(
            location=location,
            description=description,
            require_explicit_remote_signal=False,
            is_remote=True,
        )
    return False


def within_hours(dt: Optional[datetime], hours: int) -> bool:
    if dt is None:
        return False
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    posted = dt.replace(tzinfo=None) if dt.tzinfo else dt
    return posted >= cutoff
